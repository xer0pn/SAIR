/**
 * test_nonfunctional_requirements.test.tsx — TC-NF01 to TC-NF08
 * Tests for Non-Functional Requirements
 * Requirements: NF-R1 (Usability), NF-R2 (Performance), NF-R3 (Availability)
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { supabase } from '../services/supabaseClient';
import { IncidentSeverity, EmergencyDispatchStatus, EmergencyDispatchType } from '../types';
import { getSettings, getSeverityToastConfig } from '../utils/notifications';
import { AuthProvider } from '../context/AuthContext';
import { Login } from '../pages/Login';
import { Signup } from '../pages/Signup';
import { EmergencyPanel } from '../components/EmergencyPanel';

beforeEach(() => {
    vi.clearAllMocks();
    (supabase.auth.getSession as ReturnType<typeof vi.fn>).mockResolvedValue({ data: { session: null } });
    (supabase.auth.onAuthStateChange as ReturnType<typeof vi.fn>).mockReturnValue({
        data: { subscription: { unsubscribe: vi.fn() } },
    });
});

describe('NF-R1: Usability', () => {
    // TC-NF01
    it('TC-NF01: Login page has accessible form labels', async () => {
        render(<AuthProvider><Login /></AuthProvider>);
        await waitFor(() => {
            expect(screen.getByText('Email Address')).toBeDefined();
            expect(screen.getByText('Passcode')).toBeDefined();
        });
    });

    // TC-NF02
    it('TC-NF02: Signup page has role selection with correct options', () => {
        render(<Signup />);
        const select = screen.getByRole('combobox');
        const options = select.querySelectorAll('option');
        expect(options.length).toBe(2);
        expect(options[0].textContent).toContain('Operator');
        expect(options[1].textContent).toContain('Admin');
    });

    // TC-NF03
    it('TC-NF03: Severity toast config returns correct types for all levels', () => {
        expect(getSeverityToastConfig(IncidentSeverity.LOW).type).toBe('info');
        expect(getSeverityToastConfig(IncidentSeverity.MEDIUM).type).toBe('warn');
        expect(getSeverityToastConfig(IncidentSeverity.HIGH).type).toBe('warn');
        expect(getSeverityToastConfig(IncidentSeverity.CRITICAL).type).toBe('error');
    });

    // TC-NF04
    it('TC-NF04: All incident severity levels are human-readable', () => {
        const severities = Object.values(IncidentSeverity);
        expect(severities).toContain('LOW');
        expect(severities).toContain('MEDIUM');
        expect(severities).toContain('HIGH');
        expect(severities).toContain('CRITICAL');
    });

    // TC-NF05
    it('TC-NF05: EmergencyPanel shows relative time for dispatches', () => {
        const fiveMinutesAgo = new Date(Date.now() - 5 * 60000).toISOString();
        const dispatches = [{
            id: 'D-001', incidentId: '1', incidentType: 'Accident', cameraId: 'CAM-01', cameraName: 'Cam 1', location: 'Main St',
            dispatchType: EmergencyDispatchType.AMBULANCE, status: EmergencyDispatchStatus.DISPATCHED,
            estimatedArrivalMinutes: 5, timestamp: fiveMinutesAgo,
        }];
        render(<EmergencyPanel dispatches={dispatches} onNewDispatch={vi.fn()} />);
        expect(screen.getByText('5m ago')).toBeDefined();
    });
});

describe('NF-R2: Performance', () => {
    // TC-NF06
    it('TC-NF06: getSettings completes under 5ms per call', () => {
        (localStorage.getItem as ReturnType<typeof vi.fn>).mockReturnValue(null);
        const start = performance.now();
        for (let i = 0; i < 100; i++) { getSettings(); }
        const perCall = (performance.now() - start) / 100;
        expect(perCall).toBeLessThan(5);
    });

    // TC-NF07
    it('TC-NF07: getSeverityToastConfig completes under 1ms per call', () => {
        const severities = [IncidentSeverity.LOW, IncidentSeverity.MEDIUM, IncidentSeverity.HIGH, IncidentSeverity.CRITICAL];
        const start = performance.now();
        for (let i = 0; i < 1000; i++) { getSeverityToastConfig(severities[i % 4]); }
        const perCall = (performance.now() - start) / 1000;
        expect(perCall).toBeLessThan(1);
    });
});

describe('NF-R3: Availability', () => {
    // TC-NF08
    it('TC-NF08: Context hooks throw descriptive errors outside providers', async () => {
        const { useCameras } = await import('../context/CameraContext');
        const { useIncidents } = await import('../context/IncidentContext');
        const { useSignals } = await import('../context/SignalContext');

        const testHookThrows = (hook: () => any, expectedMsg: string) => {
            const ErrorComponent: React.FC = () => { hook(); return null; };
            expect(() => render(<ErrorComponent />)).toThrow(expectedMsg);
        };

        testHookThrows(useCameras, 'must be used within');
        testHookThrows(useIncidents, 'must be used within');
        testHookThrows(useSignals, 'must be used within');
    });
});
