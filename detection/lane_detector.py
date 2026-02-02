"""
Lane detector for SAIR.
Assigns vehicles to lanes using virtual zones (simple approach).
Includes LaneCalibrator for automatic lane detection at startup.

Enhanced for overhead/CCTV camera views with multiple detection strategies:
1. Road edge detection (barriers, curbs)
2. Vehicle clustering to infer lane positions
3. Improved filtering to ignore center dashed lines
"""

from typing import List, Tuple, Dict, Optional
import numpy as np
import cv2
from collections import defaultdict
from .vehicle_tracker import TrackedVehicle


class LaneCalibrator:
    """Automatic lane boundary calibration at startup.

    Enhanced for overhead/CCTV camera views using multiple strategies:
    1. Road edge detection - detects barriers, walls, curbs at road boundaries
    2. Vehicle clustering - infers lane boundaries from vehicle positions
    3. Line continuity filtering - filters out short dashed center lines
    4. Boundary prioritization - prefers outer edges over center markings

    Use this at startup to calibrate, then use static LaneDetector.
    """

    def __init__(
        self,
        num_lanes: int = 3,
        calibration_frames: int = 30,
        frame_width: int = 640,
        frame_height: int = 480,
        detection_mode: str = "hybrid"  # "edges", "vehicles", "markings", "hybrid"
    ):
        """Initialize calibrator.

        Args:
            num_lanes: Expected number of lanes
            calibration_frames: Number of frames to analyze
            frame_width: Video frame width
            frame_height: Video frame height
            detection_mode: Detection strategy to use
                - "edges": Detect road edges/barriers (best for overhead with barriers)
                - "vehicles": Infer from vehicle positions (good for busy roads)
                - "markings": Traditional lane marking detection
                - "hybrid": Combine all strategies (default, most robust)
        """
        self.num_lanes = num_lanes
        self.calibration_frames = calibration_frames
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.detection_mode = detection_mode

        # Storage for detected boundaries across frames
        self.detected_boundaries: List[List[float]] = []
        self.frames_analyzed = 0
        self.calibrated = False
        self.final_boundaries: List[float] = []

        # Vehicle position history for clustering approach
        self.vehicle_positions: List[List[int]] = []

        # Edge candidates history
        self.edge_candidates: List[List[float]] = []

        # Default fallback boundaries (equal division)
        self.fallback_boundaries = [
            (i + 1) / num_lanes for i in range(num_lanes - 1)
        ]

        # Vehicle detector for vehicle-based calibration
        self._vehicle_detector = None

    def _detect_road_edges(self, frame: np.ndarray) -> List[int]:
        """Detect road edges (barriers, walls, curbs) for overhead views.

        This works better than lane markings for overhead cameras as barriers
        and road edges are more prominent and continuous.

        Args:
            frame: BGR image

        Returns:
            List of x-coordinates where road edges were detected
        """
        height, width = frame.shape[:2]

        # Convert to grayscale
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # Apply bilateral filter to reduce noise while keeping edges
        filtered = cv2.bilateralFilter(gray, 9, 75, 75)

        # Compute gradient in x-direction to find vertical edges
        sobelx = cv2.Sobel(filtered, cv2.CV_64F, 1, 0, ksize=3)
        abs_sobelx = np.absolute(sobelx)
        sobelx_8u = np.uint8(255 * abs_sobelx / np.max(abs_sobelx) if np.max(abs_sobelx) > 0 else abs_sobelx)

        # Threshold to get strong vertical edges
        _, edge_mask = cv2.threshold(sobelx_8u, 50, 255, cv2.THRESH_BINARY)

        # Morphological operations to connect edge segments
        kernel_vertical = np.ones((15, 3), np.uint8)
        edge_mask = cv2.morphologyEx(edge_mask, cv2.MORPH_CLOSE, kernel_vertical)

        # Find contours that span significant vertical distance
        contours, _ = cv2.findContours(edge_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        edge_candidates = []
        min_height = height * 0.4  # Edge must span at least 40% of frame

        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)

            # Check if this is a tall, narrow contour (vertical edge)
            if h >= min_height and w < width * 0.1:
                # Use center x of contour
                edge_x = x + w // 2
                edge_candidates.append(edge_x)

        return edge_candidates

    def _detect_lane_markings_filtered(self, frame: np.ndarray) -> List[int]:
        """Detect lane markings with improved filtering for overhead views.

        Filters out center dashed lines by:
        1. Requiring longer continuous lines
        2. Penalizing lines in the center region
        3. Preferring solid vs dashed lines

        Args:
            frame: BGR image

        Returns:
            List of x-coordinates where lane boundaries were detected
        """
        height, width = frame.shape[:2]

        # Convert to HLS for better lane detection
        hls = cv2.cvtColor(frame, cv2.COLOR_BGR2HLS)

        # White color mask (higher threshold for overhead views)
        white_lower = np.array([0, 180, 0])
        white_upper = np.array([180, 255, 255])
        white_mask = cv2.inRange(hls, white_lower, white_upper)

        # Yellow color mask
        yellow_lower = np.array([15, 30, 100])
        yellow_upper = np.array([35, 200, 255])
        yellow_mask = cv2.inRange(hls, yellow_lower, yellow_upper)

        # Combine masks
        color_mask = cv2.bitwise_or(white_mask, yellow_mask)

        # Apply morphological operations to filter dashed lines
        # Use a tall vertical kernel to connect continuous lines
        # but leave gaps in dashed lines
        kernel_vertical = np.ones((20, 3), np.uint8)
        connected = cv2.morphologyEx(color_mask, cv2.MORPH_CLOSE, kernel_vertical)

        # Now erode to remove thin/dashed remnants
        kernel_erode = np.ones((5, 5), np.uint8)
        connected = cv2.morphologyEx(connected, cv2.MORPH_OPEN, kernel_erode)

        # Edge detection on the filtered mask
        edges = cv2.Canny(connected, 50, 150)

        # Detect lines using HoughLinesP with stricter parameters
        # Require longer lines to filter out dashed segments
        min_line_length = height // 3  # Must span 1/3 of frame height
        lines = cv2.HoughLinesP(
            edges,
            rho=1,
            theta=np.pi / 180,
            threshold=30,
            minLineLength=min_line_length,
            maxLineGap=height // 6
        )

        boundary_candidates = []

        if lines is not None:
            for line in lines:
                x1, y1, x2, y2 = line[0]
                dx = abs(x2 - x1)
                dy = abs(y2 - y1)

                # Require near-vertical lines
                if dy > 0 and dx / dy < 0.3:
                    x_avg = (x1 + x2) // 2
                    x_pct = x_avg / width

                    # Penalize lines in center region (likely center markings)
                    # Prefer lines near edges of frame
                    center_distance = abs(x_pct - 0.5)

                    # Only accept lines if they're not in the very center
                    # or if they're close to expected boundary positions
                    if center_distance > 0.1:  # Not in center 20% of frame
                        boundary_candidates.append(x_avg)
                    else:
                        # Center lines get lower priority - add with reduced weight
                        # by not adding them (they'll be outvoted by edge lines)
                        pass

        return boundary_candidates

    def _infer_lanes_from_vehicles(
        self,
        frame: np.ndarray,
        vehicle_boxes: Optional[List[Tuple[int, int, int, int]]] = None
    ) -> List[int]:
        """Infer lane boundaries from vehicle positions.

        Vehicles naturally cluster in lanes, so gaps between clusters
        indicate lane boundaries.

        Args:
            frame: BGR image (for dimensions)
            vehicle_boxes: Optional pre-detected vehicle boxes [(x1,y1,x2,y2), ...]
                          If None, will attempt to use stored positions

        Returns:
            List of x-coordinates for inferred lane boundaries
        """
        height, width = frame.shape[:2]

        if vehicle_boxes:
            # Extract center x positions of vehicles
            x_positions = [(box[0] + box[2]) // 2 for box in vehicle_boxes]
            self.vehicle_positions.append(x_positions)

        # Need enough vehicle positions to make inference
        all_positions = []
        for positions in self.vehicle_positions[-10:]:  # Use last 10 frames
            all_positions.extend(positions)

        if len(all_positions) < self.num_lanes * 2:
            return []  # Not enough data

        # Create histogram of vehicle positions
        num_bins = 30
        hist, bin_edges = np.histogram(all_positions, bins=num_bins, range=(0, width))

        # Find valleys (low points) in histogram - these are lane boundaries
        boundaries = []

        # Smooth histogram
        kernel = np.ones(3) / 3
        smoothed = np.convolve(hist, kernel, mode='same')

        # Find local minima
        for i in range(1, len(smoothed) - 1):
            if smoothed[i] < smoothed[i-1] and smoothed[i] < smoothed[i+1]:
                # This is a valley - potential lane boundary
                boundary_x = (bin_edges[i] + bin_edges[i+1]) / 2
                # Only consider boundaries not at the very edges
                if 0.15 * width < boundary_x < 0.85 * width:
                    boundaries.append(int(boundary_x))

        return boundaries

    def _filter_lane_colors(self, frame: np.ndarray) -> np.ndarray:
        """Filter for white and yellow lane markings.

        Args:
            frame: BGR image

        Returns:
            Binary mask of potential lane markings
        """
        # Convert to HLS color space (better for lane detection)
        hls = cv2.cvtColor(frame, cv2.COLOR_BGR2HLS)

        # White color mask (high lightness)
        white_lower = np.array([0, 200, 0])
        white_upper = np.array([180, 255, 255])
        white_mask = cv2.inRange(hls, white_lower, white_upper)

        # Yellow color mask
        yellow_lower = np.array([15, 30, 100])
        yellow_upper = np.array([35, 200, 255])
        yellow_mask = cv2.inRange(hls, yellow_lower, yellow_upper)

        # Combine masks
        combined = cv2.bitwise_or(white_mask, yellow_mask)

        # Clean up with morphology
        kernel = np.ones((3, 3), np.uint8)
        combined = cv2.morphologyEx(combined, cv2.MORPH_CLOSE, kernel)
        combined = cv2.morphologyEx(combined, cv2.MORPH_OPEN, kernel)

        return combined

    def _detect_vertical_lines(self, frame: np.ndarray) -> List[int]:
        """Detect vertical/near-vertical lines that could be lane boundaries.

        Args:
            frame: BGR image

        Returns:
            List of x-coordinates where lane boundaries were detected
        """
        height, width = frame.shape[:2]

        # Filter for lane colors
        color_mask = self._filter_lane_colors(frame)

        # Also do edge detection on grayscale
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(blurred, 50, 150)

        # Combine color mask and edges
        combined = cv2.bitwise_or(color_mask, edges)

        # Region of interest - focus on road area (bottom 70% of frame)
        roi_top = int(height * 0.3)
        mask = np.zeros_like(combined)
        mask[roi_top:, :] = 255
        combined = cv2.bitwise_and(combined, mask)

        # Detect lines using HoughLinesP
        lines = cv2.HoughLinesP(
            combined,
            rho=1,
            theta=np.pi / 180,
            threshold=50,
            minLineLength=height // 4,
            maxLineGap=height // 8
        )

        boundary_candidates = []

        if lines is not None:
            for line in lines:
                x1, y1, x2, y2 = line[0]

                # Calculate angle - we want near-vertical lines
                # For overhead view: truly vertical (angle ~90 degrees)
                # For dashcam: lines converging to vanishing point

                dx = abs(x2 - x1)
                dy = abs(y2 - y1)

                # For overhead camera: prefer vertical lines (dx small)
                # Threshold: dx should be less than 30% of dy
                if dy > 0 and dx / dy < 0.5:
                    # Use the x-coordinate at the bottom of the frame
                    # Interpolate to find x at y=height
                    if y2 != y1:
                        slope = (x2 - x1) / (y2 - y1)
                        x_at_bottom = x1 + slope * (height - y1)
                        x_at_bottom = max(0, min(width, x_at_bottom))
                        boundary_candidates.append(int(x_at_bottom))
                    else:
                        boundary_candidates.append((x1 + x2) // 2)

        return boundary_candidates

    def _cluster_boundaries(self, candidates: List[int], min_distance: int = 50) -> List[int]:
        """Cluster nearby boundary candidates into single boundaries.

        Args:
            candidates: List of x-coordinates
            min_distance: Minimum distance between distinct boundaries

        Returns:
            Clustered boundary x-coordinates
        """
        if not candidates:
            return []

        # Sort candidates
        sorted_candidates = sorted(candidates)

        # Cluster nearby values
        clusters = []
        current_cluster = [sorted_candidates[0]]

        for x in sorted_candidates[1:]:
            if x - current_cluster[-1] < min_distance:
                current_cluster.append(x)
            else:
                clusters.append(current_cluster)
                current_cluster = [x]
        clusters.append(current_cluster)

        # Return the mean of each cluster
        return [int(sum(c) / len(c)) for c in clusters]

    def _combine_detection_strategies(
        self,
        frame: np.ndarray,
        vehicle_boxes: Optional[List[Tuple[int, int, int, int]]] = None
    ) -> List[int]:
        """Combine multiple detection strategies for robust lane detection.

        Args:
            frame: BGR image
            vehicle_boxes: Optional detected vehicle boxes

        Returns:
            Combined and weighted list of boundary candidates
        """
        width = frame.shape[1]
        all_candidates = []

        # Strategy 1: Road edge detection (highest priority for overhead)
        if self.detection_mode in ["edges", "hybrid"]:
            edge_candidates = self._detect_road_edges(frame)
            # Double weight for edge detection (more reliable)
            all_candidates.extend(edge_candidates * 2)

        # Strategy 2: Filtered lane marking detection
        if self.detection_mode in ["markings", "hybrid"]:
            marking_candidates = self._detect_lane_markings_filtered(frame)
            all_candidates.extend(marking_candidates)

        # Strategy 3: Vehicle clustering
        if self.detection_mode in ["vehicles", "hybrid"] and vehicle_boxes:
            vehicle_candidates = self._infer_lanes_from_vehicles(frame, vehicle_boxes)
            all_candidates.extend(vehicle_candidates)

        return all_candidates

    def analyze_frame(
        self,
        frame: np.ndarray,
        vehicle_boxes: Optional[List[Tuple[int, int, int, int]]] = None
    ) -> bool:
        """Analyze a frame for lane boundaries.

        Call this for each frame during calibration.

        Args:
            frame: BGR image
            vehicle_boxes: Optional list of detected vehicle bounding boxes
                          for vehicle-based lane inference

        Returns:
            True if calibration is complete, False if more frames needed
        """
        if self.calibrated:
            return True

        height, width = frame.shape[:2]
        self.frame_width = width
        self.frame_height = height

        # Use combined detection strategies for hybrid mode
        if self.detection_mode == "hybrid":
            candidates = self._combine_detection_strategies(frame, vehicle_boxes)
        elif self.detection_mode == "edges":
            candidates = self._detect_road_edges(frame)
        elif self.detection_mode == "vehicles":
            candidates = self._infer_lanes_from_vehicles(frame, vehicle_boxes)
        else:  # "markings"
            candidates = self._detect_lane_markings_filtered(frame)

        # Cluster candidates
        clustered = self._cluster_boundaries(candidates, min_distance=width // 10)

        # Convert to percentages
        boundaries_pct = [x / width for x in clustered]

        # Filter out boundaries too close to edges
        boundaries_pct = [b for b in boundaries_pct if 0.1 < b < 0.9]

        if boundaries_pct:
            self.detected_boundaries.append(boundaries_pct)

        self.frames_analyzed += 1

        # Check if we have enough frames
        if self.frames_analyzed >= self.calibration_frames:
            self._finalize_calibration()
            return True

        return False

    def _finalize_calibration(self) -> None:
        """Finalize calibration by averaging detected boundaries."""
        if not self.detected_boundaries:
            print("[LaneCalibrator] No boundaries detected, using fallback")
            self.final_boundaries = self.fallback_boundaries
            self.calibrated = True
            return

        # Flatten all detected boundaries
        all_boundaries = []
        for frame_boundaries in self.detected_boundaries:
            all_boundaries.extend(frame_boundaries)

        if not all_boundaries:
            self.final_boundaries = self.fallback_boundaries
            self.calibrated = True
            return

        # Cluster all boundaries across frames
        sorted_boundaries = sorted(all_boundaries)

        # Use histogram-based clustering
        # Divide frame into bins and find peaks
        num_bins = 50
        hist, bin_edges = np.histogram(sorted_boundaries, bins=num_bins, range=(0.1, 0.9))

        # Find peaks (local maxima) with improved filtering
        peaks = []
        min_count = max(2, len(self.detected_boundaries) * 0.05)  # Need at least 5% of frames

        for i in range(1, len(hist) - 1):
            if hist[i] > hist[i-1] and hist[i] > hist[i+1] and hist[i] >= min_count:
                peak_pos = (bin_edges[i] + bin_edges[i+1]) / 2
                peaks.append((peak_pos, hist[i]))

        # Sort by frequency and take top N-1 boundaries
        peaks.sort(key=lambda x: x[1], reverse=True)

        num_boundaries = self.num_lanes - 1
        if len(peaks) >= num_boundaries:
            # Select boundaries that are well-spaced
            selected = self._select_well_spaced_boundaries(peaks, num_boundaries)
            self.final_boundaries = selected
        elif peaks:
            # Not enough peaks, interpolate
            selected = sorted([p[0] for p in peaks])
            # Add evenly spaced boundaries to fill gaps
            while len(selected) < num_boundaries:
                # Find largest gap and split it
                if len(selected) > 1:
                    gaps = [(selected[i+1] - selected[i], i) for i in range(len(selected)-1)]
                    if gaps:
                        largest_gap, idx = max(gaps)
                        new_boundary = selected[idx] + largest_gap / 2
                        selected.insert(idx + 1, new_boundary)
                    else:
                        selected.append(0.5)
                else:
                    # Only one boundary, add others symmetrically
                    if selected[0] < 0.5:
                        selected.append(1.0 - selected[0])
                    else:
                        selected.insert(0, 1.0 - selected[0])
            self.final_boundaries = sorted(selected[:num_boundaries])
        else:
            self.final_boundaries = self.fallback_boundaries

        self.calibrated = True
        print(f"[LaneCalibrator] Calibration complete: {self.final_boundaries}")
        print(f"[LaneCalibrator] Mode: {self.detection_mode}, Frames analyzed: {self.frames_analyzed}")

    def _select_well_spaced_boundaries(
        self,
        peaks: List[Tuple[float, int]],
        num_boundaries: int
    ) -> List[float]:
        """Select boundaries that are well-spaced across the frame.

        Avoids selecting multiple boundaries that are too close together
        (which happens when center dashed lines are detected).

        Args:
            peaks: List of (position, count) tuples sorted by count
            num_boundaries: Number of boundaries to select

        Returns:
            List of well-spaced boundary positions
        """
        min_spacing = 0.8 / (num_boundaries + 1)  # Minimum spacing between boundaries

        selected = []
        for pos, count in peaks:
            # Check if this position is far enough from all selected
            too_close = False
            for existing in selected:
                if abs(pos - existing) < min_spacing:
                    too_close = True
                    break

            if not too_close:
                selected.append(pos)
                if len(selected) >= num_boundaries:
                    break

        return sorted(selected)

    def get_boundaries(self) -> List[float]:
        """Get the calibrated boundaries.

        Returns:
            List of boundary positions as percentages (0.0-1.0)
        """
        if self.calibrated:
            return self.final_boundaries
        return self.fallback_boundaries

    def is_calibrated(self) -> bool:
        """Check if calibration is complete."""
        return self.calibrated

    def reset(self) -> None:
        """Reset calibration to start fresh."""
        self.detected_boundaries = []
        self.frames_analyzed = 0
        self.calibrated = False
        self.final_boundaries = []


class LaneDetector:
    """Virtual lane detection using frame width divisions.

    Simple approach: Divide frame into N vertical zones (lanes).
    More robust than trying to detect actual lane markings.
    """

    def __init__(
        self,
        num_lanes: int = 3,
        boundaries: Optional[List[float]] = None,
        frame_width: int = 640
    ):
        """Initialize lane detector.

        Args:
            num_lanes: Number of lanes to detect
            boundaries: Custom lane boundary positions as percentages (0.0-1.0)
                       If None, lanes are evenly divided
            frame_width: Width of video frame in pixels
        """
        self.num_lanes = num_lanes
        self.frame_width = frame_width

        if boundaries:
            self.boundaries = boundaries
        else:
            # Evenly divide frame into lanes
            self.boundaries = [
                (i + 1) / num_lanes for i in range(num_lanes - 1)
            ]

    def get_lane(self, x: int) -> int:
        """Get lane number for an x-coordinate.

        Args:
            x: X-coordinate in pixels

        Returns:
            Lane number (1-indexed)
        """
        x_ratio = x / self.frame_width

        for i, boundary in enumerate(self.boundaries):
            if x_ratio < boundary:
                return i + 1

        return self.num_lanes

    def assign_lanes(self, vehicles: List[TrackedVehicle]) -> List[TrackedVehicle]:
        """Assign lane numbers to tracked vehicles.
        
        Uses the bottom-center of the bounding box (where the vehicle contacts
        the road) for more accurate lane assignment in perspective camera views.

        Args:
            vehicles: List of tracked vehicles

        Returns:
            Same vehicles with lane attribute updated
        """
        for vehicle in vehicles:
            # Use bottom-center of bbox instead of centroid for perspective accuracy
            x1, y1, x2, y2 = vehicle.bbox
            bottom_center_x = (x1 + x2) // 2
            vehicle.lane = self.get_lane(bottom_center_x)

        return vehicles

    def get_lane_boundaries_pixels(self) -> List[int]:
        """Get lane boundary positions in pixels.

        Returns:
            List of x-coordinates for lane boundaries
        """
        return [int(b * self.frame_width) for b in self.boundaries]

    def get_lane_status(
        self,
        vehicles: List[TrackedVehicle],
        stationary_threshold: float = 60.0
    ) -> Dict[int, str]:
        """Get status of each lane based on vehicles.

        Args:
            vehicles: List of tracked vehicles with lane assignments
            stationary_threshold: Seconds - vehicle stationary longer than this blocks lane

        Returns:
            Dictionary mapping lane number to status ("normal" or "blocked")
        """
        lane_status = {i: "normal" for i in range(1, self.num_lanes + 1)}

        for vehicle in vehicles:
            if vehicle.lane > 0 and vehicle.stationary_duration >= stationary_threshold:
                lane_status[vehicle.lane] = "blocked"

        return lane_status

    def draw_lanes(
        self,
        frame: np.ndarray,
        lane_status: Optional[Dict[int, str]] = None,
        line_color: Tuple[int, int, int] = (255, 255, 0),
        blocked_color: Tuple[int, int, int] = (0, 0, 255),
        normal_color: Tuple[int, int, int] = (0, 255, 0)
    ) -> np.ndarray:
        """Draw lane boundaries and status on frame.

        Args:
            frame: BGR image
            lane_status: Optional dict of lane statuses for coloring
            line_color: Color for boundary lines
            blocked_color: Color for blocked lane labels
            normal_color: Color for normal lane labels

        Returns:
            Annotated frame
        """
        import cv2

        annotated = frame.copy()
        height = frame.shape[0]

        # Draw lane boundary lines
        for x in self.get_lane_boundaries_pixels():
            cv2.line(annotated, (x, 0), (x, height), line_color, 2)

        # Draw lane labels
        if lane_status is None:
            lane_status = {i: "normal" for i in range(1, self.num_lanes + 1)}

        boundaries_px = [0] + self.get_lane_boundaries_pixels() + [self.frame_width]

        for lane_num in range(1, self.num_lanes + 1):
            # Calculate lane center
            left = boundaries_px[lane_num - 1]
            right = boundaries_px[lane_num]
            center_x = (left + right) // 2

            status = lane_status.get(lane_num, "normal")
            color = blocked_color if status == "blocked" else normal_color
            label = f"L{lane_num}: {status.upper()}"

            # Draw label at top of lane
            cv2.putText(
                annotated,
                label,
                (center_x - 50, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                color,
                2
            )

        return annotated


class HoughLaneDetector:
    """Lane detection using Hough Line Transform.

    More sophisticated approach that detects actual lane markings.
    Use this if the camera view has clear lane lines.
    """

    def __init__(
        self,
        num_lanes: int = 3,
        canny_low: int = 50,
        canny_high: int = 150,
        hough_threshold: int = 50
    ):
        """Initialize Hough-based lane detector.

        Args:
            num_lanes: Expected number of lanes
            canny_low: Canny edge detection low threshold
            canny_high: Canny edge detection high threshold
            hough_threshold: Hough line detection threshold
        """
        self.num_lanes = num_lanes
        self.canny_low = canny_low
        self.canny_high = canny_high
        self.hough_threshold = hough_threshold
        self.detected_boundaries: List[int] = []

    def detect_lanes(self, frame: np.ndarray) -> List[int]:
        """Detect lane boundaries using Hough Transform.

        Args:
            frame: BGR image

        Returns:
            List of x-coordinates for detected lane boundaries
        """
        import cv2

        # Convert to grayscale
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # Apply Gaussian blur
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)

        # Edge detection
        edges = cv2.Canny(blurred, self.canny_low, self.canny_high)

        # Region of interest (lower half of frame - road area)
        height, width = edges.shape
        mask = np.zeros_like(edges)
        polygon = np.array([
            [(0, height), (0, height // 2), (width, height // 2), (width, height)]
        ])
        cv2.fillPoly(mask, polygon, 255)
        masked_edges = cv2.bitwise_and(edges, mask)

        # Detect lines
        lines = cv2.HoughLinesP(
            masked_edges,
            rho=1,
            theta=np.pi / 180,
            threshold=self.hough_threshold,
            minLineLength=50,
            maxLineGap=30
        )

        # Extract vertical-ish lines as potential lane boundaries
        boundaries = []
        if lines is not None:
            for line in lines:
                x1, y1, x2, y2 = line[0]
                # Check if line is mostly vertical (lane boundary)
                if abs(x2 - x1) < 50:  # Near-vertical
                    avg_x = (x1 + x2) // 2
                    boundaries.append(avg_x)

        # Cluster and sort boundaries
        if boundaries:
            boundaries = sorted(set(boundaries))
            # Keep only boundaries that are spaced apart
            filtered = [boundaries[0]]
            for b in boundaries[1:]:
                if b - filtered[-1] > width // (self.num_lanes + 1):
                    filtered.append(b)
            self.detected_boundaries = filtered[:self.num_lanes - 1]

        return self.detected_boundaries


class PerspectiveLaneDetector:
    """Perspective-aware lane detection using Hough Line Transform.
    
    Detects actual lane markings accounting for road perspective.
    Lines are classified by slope and grouped into lane boundaries.
    """
    
    def __init__(
        self,
        num_lanes: int = 3,
        frame_width: int = 640,
        frame_height: int = 480,
        canny_low: int = 50,
        canny_high: int = 150,
        hough_threshold: int = 30,
        min_line_length: int = 40,
        max_line_gap: int = 100
    ):
        """Initialize perspective lane detector.
        
        Args:
            num_lanes: Expected number of lanes
            frame_width: Width of video frame
            frame_height: Height of video frame
            canny_low: Canny edge detection low threshold
            canny_high: Canny edge detection high threshold  
            hough_threshold: Hough line detection threshold
            min_line_length: Minimum line length for detection
            max_line_gap: Maximum gap between line segments
        """
        self.num_lanes = num_lanes
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.canny_low = canny_low
        self.canny_high = canny_high
        self.hough_threshold = hough_threshold
        self.min_line_length = min_line_length
        self.max_line_gap = max_line_gap
        
        # Detected lane lines as (x1, y1, x2, y2) tuples
        self.lane_lines: List[Tuple[int, int, int, int]] = []
        # Fallback boundaries when detection fails
        self.fallback_boundaries = [
            (i + 1) / num_lanes for i in range(num_lanes - 1)
        ]
        # Smoothing - keep last N detected lines for stability
        self.line_history: List[List[Tuple[int, int, int, int]]] = []
        self.history_size = 5
        
    def _make_line_coords(self, line_params: Tuple[float, float]) -> Tuple[int, int, int, int]:
        """Convert slope/intercept to line coordinates spanning the frame.
        
        Args:
            line_params: (slope, intercept) tuple
            
        Returns:
            (x1, y1, x2, y2) line coordinates
        """
        slope, intercept = line_params
        
        # Line goes from bottom to middle of frame
        y1 = self.frame_height  # bottom
        y2 = int(self.frame_height * 0.5)  # middle
        
        # Avoid division by zero for near-horizontal lines
        if abs(slope) < 0.001:
            return (0, 0, 0, 0)
            
        x1 = int((y1 - intercept) / slope)
        x2 = int((y2 - intercept) / slope)
        
        return (x1, y1, x2, y2)
    
    def _average_lines(self, lines: List[Tuple[int, int, int, int]], frame_width: int) -> List[Tuple[int, int, int, int]]:
        """Average detected lines into lane boundaries.
        
        Lines are classified by slope:
        - Negative slope = left-leaning (left lanes)
        - Positive slope = right-leaning (right lanes)
        
        Args:
            lines: List of (x1, y1, x2, y2) line tuples
            frame_width: Width of frame for center reference
            
        Returns:
            List of averaged lane boundary lines
        """
        left_lines = []
        right_lines = []
        
        for x1, y1, x2, y2 in lines:
            if x2 == x1:
                continue  # Skip vertical lines (infinite slope)
                
            slope = (y2 - y1) / (x2 - x1)
            intercept = y1 - slope * x1
            
            # Filter out near-horizontal lines
            if abs(slope) < 0.3:
                continue
                
            # Classify by slope and position
            mid_x = (x1 + x2) / 2
            if slope < 0 and mid_x < frame_width / 2:
                left_lines.append((slope, intercept))
            elif slope > 0 and mid_x > frame_width / 2:
                right_lines.append((slope, intercept))
        
        result = []
        
        # Average left lines
        if left_lines:
            avg_slope = sum(l[0] for l in left_lines) / len(left_lines)
            avg_intercept = sum(l[1] for l in left_lines) / len(left_lines)
            line = self._make_line_coords((avg_slope, avg_intercept))
            if line != (0, 0, 0, 0):
                result.append(line)
        
        # Average right lines  
        if right_lines:
            avg_slope = sum(l[0] for l in right_lines) / len(right_lines)
            avg_intercept = sum(l[1] for l in right_lines) / len(right_lines)
            line = self._make_line_coords((avg_slope, avg_intercept))
            if line != (0, 0, 0, 0):
                result.append(line)
                
        return result
    
    def detect_lanes(self, frame: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """Detect lane boundaries using Hough Transform with perspective.
        
        Args:
            frame: BGR image
            
        Returns:
            List of (x1, y1, x2, y2) tuples for each detected lane line
        """
        import cv2
        
        height, width = frame.shape[:2]
        self.frame_height = height
        self.frame_width = width
        
        # Convert to grayscale
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Apply Gaussian blur
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Edge detection  
        edges = cv2.Canny(blurred, self.canny_low, self.canny_high)
        
        # Region of interest (bottom portion of frame - road area)
        mask = np.zeros_like(edges)
        roi_vertices = np.array([
            [(0, height),
             (width * 0.1, height * 0.5),
             (width * 0.9, height * 0.5),
             (width, height)]
        ], dtype=np.int32)
        cv2.fillPoly(mask, roi_vertices, 255)
        masked_edges = cv2.bitwise_and(edges, mask)
        
        # Detect lines using HoughLinesP
        lines = cv2.HoughLinesP(
            masked_edges,
            rho=1,
            theta=np.pi / 180,
            threshold=self.hough_threshold,
            minLineLength=self.min_line_length,
            maxLineGap=self.max_line_gap
        )
        
        detected_lines = []
        if lines is not None:
            for line in lines:
                detected_lines.append(tuple(line[0]))
        
        # Average lines into lane boundaries
        averaged = self._average_lines(detected_lines, width)
        
        # Add to history for smoothing
        if averaged:
            self.line_history.append(averaged)
            if len(self.line_history) > self.history_size:
                self.line_history.pop(0)
        
        # Use averaged history for stability
        if self.line_history:
            # Flatten and re-average across history
            all_left = []
            all_right = []
            for hist_lines in self.line_history:
                for x1, y1, x2, y2 in hist_lines:
                    mid_x = (x1 + x2) / 2
                    if mid_x < width / 2:
                        all_left.append((x1, y1, x2, y2))
                    else:
                        all_right.append((x1, y1, x2, y2))
            
            self.lane_lines = []
            if all_left:
                avg_line = (
                    int(sum(l[0] for l in all_left) / len(all_left)),
                    int(sum(l[1] for l in all_left) / len(all_left)),
                    int(sum(l[2] for l in all_left) / len(all_left)),
                    int(sum(l[3] for l in all_left) / len(all_left))
                )
                self.lane_lines.append(avg_line)
            if all_right:
                avg_line = (
                    int(sum(l[0] for l in all_right) / len(all_right)),
                    int(sum(l[1] for l in all_right) / len(all_right)),
                    int(sum(l[2] for l in all_right) / len(all_right)),
                    int(sum(l[3] for l in all_right) / len(all_right))
                )
                self.lane_lines.append(avg_line)
        
        return self.lane_lines
    
    def get_lane(self, x: int, y: int) -> int:
        """Get lane number for a point using detected lane lines.
        
        Args:
            x: X-coordinate
            y: Y-coordinate
            
        Returns:
            Lane number (1-indexed)
        """
        if not self.lane_lines:
            # Fallback to simple division
            x_ratio = x / self.frame_width
            for i, boundary in enumerate(self.fallback_boundaries):
                if x_ratio < boundary:
                    return i + 1
            return self.num_lanes
        
        # Sort lanes by x position at the given y
        lane_x_positions = []
        for x1, y1, x2, y2 in self.lane_lines:
            if y2 != y1:
                slope = (x2 - x1) / (y2 - y1)
                x_at_y = x1 + slope * (y - y1)
                lane_x_positions.append(x_at_y)
        
        lane_x_positions.sort()
        
        # Determine lane based on x position relative to lane lines
        for i, lane_x in enumerate(lane_x_positions):
            if x < lane_x:
                return i + 1
        return len(lane_x_positions) + 1
    
    def assign_lanes(self, vehicles: List[TrackedVehicle]) -> List[TrackedVehicle]:
        """Assign lane numbers to tracked vehicles.
        
        Uses the bottom-center of the bounding box for lane assignment.
        
        Args:
            vehicles: List of tracked vehicles
            
        Returns:
            Same vehicles with lane attribute updated
        """
        for vehicle in vehicles:
            x1, y1, x2, y2 = vehicle.bbox
            bottom_center_x = (x1 + x2) // 2
            bottom_y = y2
            vehicle.lane = self.get_lane(bottom_center_x, bottom_y)
        
        return vehicles
    
    def get_lane_status(
        self,
        vehicles: List[TrackedVehicle],
        stationary_threshold: float = 60.0
    ) -> Dict[int, str]:
        """Get status of each lane based on vehicles.
        
        Args:
            vehicles: List of tracked vehicles with lane assignments
            stationary_threshold: Seconds - vehicle stationary longer than this blocks lane
            
        Returns:
            Dictionary mapping lane number to status ("normal" or "blocked")
        """
        lane_status = {i: "normal" for i in range(1, self.num_lanes + 1)}
        
        for vehicle in vehicles:
            if vehicle.lane > 0 and vehicle.stationary_duration >= stationary_threshold:
                lane_status[vehicle.lane] = "blocked"
        
        return lane_status
    
    def draw_lanes(
        self,
        frame: np.ndarray,
        lane_status: Optional[Dict[int, str]] = None,
        line_color: Tuple[int, int, int] = (255, 255, 0),
        blocked_color: Tuple[int, int, int] = (0, 0, 255),
        normal_color: Tuple[int, int, int] = (0, 255, 0)
    ) -> np.ndarray:
        """Draw detected lane boundaries and status on frame.
        
        Args:
            frame: BGR image
            lane_status: Optional dict of lane statuses for coloring
            line_color: Color for lane boundary lines (cyan)
            blocked_color: Color for blocked lane labels
            normal_color: Color for normal lane labels
            
        Returns:
            Annotated frame
        """
        import cv2
        
        annotated = frame.copy()
        height, width = frame.shape[:2]
        
        if lane_status is None:
            lane_status = {i: "normal" for i in range(1, self.num_lanes + 1)}
        
        # Draw detected lane lines
        if self.lane_lines:
            for x1, y1, x2, y2 in self.lane_lines:
                cv2.line(annotated, (x1, y1), (x2, y2), line_color, 3)
        else:
            # Fallback: draw vertical lines if no lanes detected
            for boundary in self.fallback_boundaries:
                x = int(boundary * width)
                cv2.line(annotated, (x, 0), (x, height), line_color, 2)
        
        # Draw lane labels at top
        num_detected = len(self.lane_lines) + 1
        actual_lanes = max(self.num_lanes, num_detected)
        
        for lane_num in range(1, actual_lanes + 1):
            status = lane_status.get(lane_num, "normal")
            color = blocked_color if status == "blocked" else normal_color
            label = f"L{lane_num}: {status.upper()}"
            
            # Position label based on lane
            x_pos = int((lane_num - 0.5) * width / actual_lanes) - 40
            x_pos = max(10, min(x_pos, width - 100))
            
            cv2.putText(
                annotated,
                label,
                (x_pos, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                color,
                2
            )
        
        return annotated

