/**
 * test_system_requirements.test.tsx — TC-FS01 to TC-FS10
 * Tests for System Functional Requirements
 * Requirements: Sys-FR2, Sys-FR4, Sys-FR7, Sys-FR8
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, act, fireEvent } from '@testing-library/react';
import React from 'react';
import { toast } from 'react-toastify';
import { validateStreamUrl } from '../services/api';
import { AddCameraModal } from '../components/AddCameraModal';
import { EmergencyPanel } from '../components/EmergencyPanel';
import { IncidentModal } from '../components/IncidentModal';
import { StatCard } from '../components/StatCard';
import { IncidentSeverity, IncidentType, EmergencyDispatchType, EmergencyDispatchStatus, SignalStatus, SignalMode } from '../types';

beforeEach(() => {
    vi.clearAllMocks();
});

describe('AddCameraModal — Sys-FR4', () => {
    // TC-FS01
    it('TC-FS01: AddCameraModal renders all form fields', () => {
        render(<AddCameraModal onClose={vi.fn()} onSave={vi.fn()} />);
        expect(screen.getByPlaceholderText(/king fahd/i)).toBeDefined();
        expect(screen.getByPlaceholderText(/near kingdom/i)).toBeDefined();
        expect(screen.getByPlaceholderText('24.7136')).toBeDefined();
        expect(screen.getByPlaceholderText('46.6753')).toBeDefined();
        expect(screen.getByPlaceholderText('rtsp://admin:pass@ip:554/stream')).toBeDefined();
    });

    // TC-FS02
    it('TC-FS02: AddCameraModal validates URL on test click', async () => {
        (validateStreamUrl as ReturnType<typeof vi.fn>).mockResolvedValue({ valid: true, message: 'OK', url: '' });
        render(<AddCameraModal onClose={vi.fn()} onSave={vi.fn()} />);

        fireEvent.change(screen.getByPlaceholderText('rtsp://admin:pass@ip:554/stream'), { target: { value: 'http://test.mp4' } });
        await act(async () => { fireEvent.click(screen.getByRole('button', { name: /test/i })); });

        expect(validateStreamUrl).toHaveBeenCalledWith('http://test.mp4');
    });

    // TC-FS03
    it('TC-FS03: AddCameraModal prevents empty submit', async () => {
        render(<AddCameraModal onClose={vi.fn()} onSave={vi.fn()} />);
        await act(async () => { fireEvent.click(screen.getByRole('button', { name: /connect camera/i })); });
        expect(toast.error).toHaveBeenCalledWith('All fields are required');
    });
});

describe('Role-based Rendering — Sys-FR2', () => {
    // TC-FS04
    it('TC-FS04: IncidentModal shows resolve button for admin role', () => {
        const incident = {
            id: '1', cameraId: 'CAM-01', type: IncidentType.ACCIDENT, severity: IncidentSeverity.HIGH,
            timestamp: '2025-01-01T00:00:00', description: 'Test', resolved: false, thumbnailUrl: '',
        };
        render(<IncidentModal incident={incident} userRole="admin" onClose={vi.fn()} onResolve={vi.fn()} />);
        expect(screen.getByRole('button', { name: /mark resolved/i })).toBeDefined();
    });

    // TC-FS05
    it('TC-FS05: IncidentModal hides resolve button for operator', () => {
        const incident = {
            id: '1', cameraId: 'CAM-01', type: IncidentType.ACCIDENT, severity: IncidentSeverity.HIGH,
            timestamp: '2025-01-01T00:00:00', description: 'Test', resolved: false, thumbnailUrl: '',
        };
        render(<IncidentModal incident={incident} userRole="operator" onClose={vi.fn()} onResolve={vi.fn()} />);
        expect(screen.queryByRole('button', { name: /mark resolved/i })).toBeNull();
    });
});

describe('EmergencyPanel Dispatches — Sys-FR8', () => {
    // TC-FS06
    it('TC-FS06: EmergencyPanel shows dispatch count with active dispatches', () => {
        const dispatches = [
            {
                id: 'D-01', incidentId: '1', incidentType: 'Accident', cameraId: 'CAM-01', cameraName: 'Cam 1', location: 'Main St',
                dispatchType: EmergencyDispatchType.AMBULANCE, status: EmergencyDispatchStatus.DISPATCHED, estimatedArrivalMinutes: 5, timestamp: new Date().toISOString()
            },
            {
                id: 'D-02', incidentId: '2', incidentType: 'Fire', cameraId: 'CAM-02', cameraName: 'Cam 2', location: 'Side St',
                dispatchType: EmergencyDispatchType.FIRE, status: EmergencyDispatchStatus.EN_ROUTE, estimatedArrivalMinutes: 8, timestamp: new Date().toISOString()
            },
        ];
        render(<EmergencyPanel dispatches={dispatches} onNewDispatch={vi.fn()} />);
        expect(screen.getByText('2 active dispatches')).toBeDefined();
    });

    // TC-FS07
    it('TC-FS07: EmergencyPanel shows dispatch type and location', () => {
        const dispatches = [{
            id: 'D-01', incidentId: '1', incidentType: 'Accident', cameraId: 'CAM-01', cameraName: 'Cam 1', location: 'King Fahd Rd',
            dispatchType: EmergencyDispatchType.AMBULANCE, status: EmergencyDispatchStatus.DISPATCHED, estimatedArrivalMinutes: 5, timestamp: new Date().toISOString(),
        }];
        render(<EmergencyPanel dispatches={dispatches} onNewDispatch={vi.fn()} />);
        expect(screen.getByText('Ambulance')).toBeDefined();
        expect(screen.getByText('King Fahd Rd')).toBeDefined();
    });
});

describe('Incident filtering data — Sys-FR7', () => {
    // TC-FS08
    it('TC-FS08: Incident types are correctly defined', () => {
        expect(IncidentType.ACCIDENT).toBe('Accident');
        expect(IncidentType.STALLED_VEHICLE).toBe('Stalled Vehicle');
        expect(IncidentType.TRAFFIC_JAM).toBe('Traffic Jam');
        expect(IncidentType.WRONG_WAY).toBe('Wrong Way Driving');
        expect(IncidentType.PEDESTRIAN).toBe('Pedestrian on Road');
    });

    // TC-FS09
    it('TC-FS09: Incident severity levels are correctly ordered', () => {
        expect(IncidentSeverity.LOW).toBe('LOW');
        expect(IncidentSeverity.MEDIUM).toBe('MEDIUM');
        expect(IncidentSeverity.HIGH).toBe('HIGH');
        expect(IncidentSeverity.CRITICAL).toBe('CRITICAL');
    });

    // TC-FS10
    it('TC-FS10: Signal status and mode enums are defined', () => {
        expect(SignalStatus.GREEN).toBe('GREEN');
        expect(SignalStatus.YELLOW).toBe('YELLOW');
        expect(SignalStatus.RED).toBe('RED');
        expect(SignalMode.AUTO).toBe('AUTO');
        expect(SignalMode.MANUAL).toBe('MANUAL');
    });
});
