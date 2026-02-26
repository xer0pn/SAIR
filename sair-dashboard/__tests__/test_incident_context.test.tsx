/**
 * test_incident_context.test.tsx — TC-FI01 to TC-FI10
 * Tests for IncidentContext provider
 * Requirements: User-FR1 (Alerts), User-FR4 (Emergency), User-FR5 (Manual Control), Sys-FR2 (Dashboard)
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, act, waitFor } from '@testing-library/react';
import React from 'react';
import { IncidentProvider, useIncidents } from '../context/IncidentContext';
import { getIncidents, resolveIncident as apiResolveIncident } from '../services/api';
import { IncidentSeverity, IncidentType } from '../types';

// Helper component to consume IncidentContext
const TestConsumer: React.FC = () => {
    const { incidents, isLoading, activeIncidentsCount, addIncident, resolveIncident, getIncidentsByCamera, emergencyDispatches, addEmergencyDispatch } = useIncidents();
    return (
        <div>
            <span data-testid="loading">{String(isLoading)}</span>
            <span data-testid="count">{incidents.length}</span>
            <span data-testid="active-count">{activeIncidentsCount}</span>
            <span data-testid="dispatch-count">{emergencyDispatches.length}</span>
            {incidents.map(i => (
                <span key={i.id} data-testid={`incident-${i.id}`}>{i.type} - {i.severity} - {String(i.resolved)}</span>
            ))}
            <button data-testid="add-btn" onClick={() => addIncident({
                id: 'INC-NEW', cameraId: 'CAM-01', type: IncidentType.ACCIDENT, severity: IncidentSeverity.HIGH,
                timestamp: new Date().toISOString(), description: 'Test', resolved: false, thumbnailUrl: '',
            })}>Add</button>
            <button data-testid="resolve-btn" onClick={() => resolveIncident('1')}>Resolve</button>
            <button data-testid="filter-btn" onClick={() => {
                const filtered = getIncidentsByCamera('CAM-01');
                document.getElementById('filtered-output')!.textContent = String(filtered.length);
            }}>Filter</button>
            <span id="filtered-output" data-testid="filtered-output"></span>
            <button data-testid="dispatch-btn" onClick={() => addEmergencyDispatch({
                id: 'D-001', incidentId: '1', incidentType: 'Accident', cameraId: 'CAM-01',
                cameraName: 'Cam 1', location: 'Loc', dispatchType: 'Ambulance' as any,
                status: 'Dispatched' as any, estimatedArrivalMinutes: 5, timestamp: new Date().toISOString(),
            })}>Dispatch</button>
        </div>
    );
};

beforeEach(() => {
    vi.clearAllMocks();
});

describe('IncidentContext Provider — User-FR1 / Sys-FR2', () => {

    // TC-FI01
    it('TC-FI01: provides loading state initially', async () => {
        (getIncidents as ReturnType<typeof vi.fn>).mockResolvedValue([]);

        render(
            <IncidentProvider>
                <TestConsumer />
            </IncidentProvider>
        );

        // After API call resolves, loading becomes false
        await waitFor(() => {
            expect(screen.getByTestId('loading').textContent).toBe('false');
        });
    });

    // TC-FI02
    it('TC-FI02: refreshIncidents loads incidents from API', async () => {
        (getIncidents as ReturnType<typeof vi.fn>).mockResolvedValue([
            { id: 1, camera_id: 'CAM-01', incident_type: 'accident', severity: 'high', lane: 1, confidence: 0.9, duration_seconds: 120, status: 'active', timestamp: '2025-01-01T00:00:00' },
            { id: 2, camera_id: 'CAM-02', incident_type: 'accident', severity: 'low', lane: 2, confidence: 0.8, duration_seconds: 60, status: 'resolved', timestamp: '2025-01-01T00:01:00' },
        ]);

        render(
            <IncidentProvider>
                <TestConsumer />
            </IncidentProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('count').textContent).toBe('2');
        });
    });

    // TC-FI03
    it('TC-FI03: addIncident prepends new incident to list', async () => {
        (getIncidents as ReturnType<typeof vi.fn>).mockResolvedValue([]);

        render(
            <IncidentProvider>
                <TestConsumer />
            </IncidentProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('loading').textContent).toBe('false');
        });

        await act(async () => {
            screen.getByTestId('add-btn').click();
        });

        expect(screen.getByTestId('count').textContent).toBe('1');
        expect(screen.getByTestId('incident-INC-NEW')).toBeDefined();
    });

    // TC-FI04
    it('TC-FI04: resolveIncident optimistically updates to resolved', async () => {
        (getIncidents as ReturnType<typeof vi.fn>).mockResolvedValue([
            { id: 1, camera_id: 'CAM-01', incident_type: 'accident', severity: 'high', lane: 1, confidence: 0.9, duration_seconds: 120, status: 'active', timestamp: '2025-01-01T00:00:00' },
        ]);
        (apiResolveIncident as ReturnType<typeof vi.fn>).mockResolvedValue({ status: 'ok' });

        render(
            <IncidentProvider>
                <TestConsumer />
            </IncidentProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('count').textContent).toBe('1');
        });

        await act(async () => {
            screen.getByTestId('resolve-btn').click();
        });

        await waitFor(() => {
            expect(screen.getByTestId('incident-1').textContent).toContain('true');
        });
    });

    // TC-FI05
    it('TC-FI05: resolveIncident reverts on API error', async () => {
        (getIncidents as ReturnType<typeof vi.fn>).mockResolvedValue([
            { id: 1, camera_id: 'CAM-01', incident_type: 'accident', severity: 'high', lane: 1, confidence: 0.9, duration_seconds: 120, status: 'active', timestamp: '2025-01-01T00:00:00' },
        ]);
        (apiResolveIncident as ReturnType<typeof vi.fn>).mockRejectedValue(new Error('Network error'));

        render(
            <IncidentProvider>
                <TestConsumer />
            </IncidentProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('count').textContent).toBe('1');
        });

        await act(async () => {
            screen.getByTestId('resolve-btn').click();
        });

        // Should revert back to unresolved
        await waitFor(() => {
            expect(screen.getByTestId('incident-1').textContent).toContain('false');
        });
    });

    // TC-FI06
    it('TC-FI06: getIncidentsByCamera filters correctly', async () => {
        (getIncidents as ReturnType<typeof vi.fn>).mockResolvedValue([
            { id: 1, camera_id: 'CAM-01', incident_type: 'accident', severity: 'high', lane: 1, confidence: 0.9, duration_seconds: 120, status: 'active', timestamp: '2025-01-01T00:00:00' },
            { id: 2, camera_id: 'CAM-02', incident_type: 'accident', severity: 'low', lane: 2, confidence: 0.8, duration_seconds: 60, status: 'active', timestamp: '2025-01-01T00:01:00' },
        ]);

        render(
            <IncidentProvider>
                <TestConsumer />
            </IncidentProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('count').textContent).toBe('2');
        });

        await act(async () => {
            screen.getByTestId('filter-btn').click();
        });

        expect(screen.getByTestId('filtered-output').textContent).toBe('1');
    });

    // TC-FI07
    it('TC-FI07: activeIncidentsCount excludes resolved incidents', async () => {
        (getIncidents as ReturnType<typeof vi.fn>).mockResolvedValue([
            { id: 1, camera_id: 'CAM-01', incident_type: 'accident', severity: 'high', lane: 1, confidence: 0.9, duration_seconds: 120, status: 'active', timestamp: '2025-01-01T00:00:00' },
            { id: 2, camera_id: 'CAM-02', incident_type: 'accident', severity: 'low', lane: 2, confidence: 0.8, duration_seconds: 60, status: 'resolved', timestamp: '2025-01-01T00:01:00' },
            { id: 3, camera_id: 'CAM-03', incident_type: 'accident', severity: 'medium', lane: 1, confidence: 0.7, duration_seconds: 90, status: 'active', timestamp: '2025-01-01T00:02:00' },
        ]);

        render(
            <IncidentProvider>
                <TestConsumer />
            </IncidentProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('active-count').textContent).toBe('2');
        });
    });

    // TC-FI08
    it('TC-FI08: addEmergencyDispatch prepends dispatch to list', async () => {
        (getIncidents as ReturnType<typeof vi.fn>).mockResolvedValue([]);

        render(
            <IncidentProvider>
                <TestConsumer />
            </IncidentProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('loading').textContent).toBe('false');
        });

        await act(async () => {
            screen.getByTestId('dispatch-btn').click();
        });

        expect(screen.getByTestId('dispatch-count').textContent).toBe('1');
    });

    // TC-FI09
    it('TC-FI09: useIncidents throws outside provider (NF-R3)', () => {
        const ErrorComponent: React.FC = () => {
            useIncidents();
            return null;
        };

        expect(() => {
            render(<ErrorComponent />);
        }).toThrow('useIncidents must be used within an IncidentProvider');
    });

    // TC-FI10
    it('TC-FI10: apiToIncident maps severity correctly', async () => {
        (getIncidents as ReturnType<typeof vi.fn>).mockResolvedValue([
            { id: 1, camera_id: 'CAM-01', incident_type: 'accident', severity: 'high', lane: 1, confidence: 0.9, duration_seconds: 600, status: 'active', timestamp: '2025-01-01T00:00:00' },
        ]);

        render(
            <IncidentProvider>
                <TestConsumer />
            </IncidentProvider>
        );

        await waitFor(() => {
            expect(screen.getByTestId('incident-1').textContent).toContain('HIGH');
        });
    });
});
