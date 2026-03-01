/**
 * Vitest Global Setup — Mocks for SAIR Dashboard Frontend Tests
 */
import '@testing-library/jest-dom';
import { vi } from 'vitest';

// ─── Mock react-toastify ────────────────────────────────────────────
vi.mock('react-toastify', () => ({
    toast: {
        success: vi.fn(),
        error: vi.fn(),
        info: vi.fn(),
        warn: vi.fn(),
    },
    ToastContainer: () => null,
}));

// ─── Mock react-router-dom ──────────────────────────────────────────
const mockNavigate = vi.fn();
vi.mock('react-router-dom', () => ({
    useNavigate: () => mockNavigate,
    Link: ({ children, to }: { children: React.ReactNode; to: string }) => children,
    NavLink: ({ children, to, className }: any) => {
        // NavLink might pass `isActive` inside a function child
        if (typeof children === 'function') {
            return children({ isActive: false });
        }
        return children;
    },
    BrowserRouter: ({ children }: { children: React.ReactNode }) => children,
    MemoryRouter: ({ children }: { children: React.ReactNode }) => children,
    Routes: ({ children }: { children: React.ReactNode }) => children,
    Route: ({ children }: { children: React.ReactNode, path?: string, element?: React.ReactNode }) => children,
    Outlet: ({ children }: { children?: React.ReactNode }) => children || null,
    useLocation: () => ({ pathname: '/' }),
}));

// ─── Mock Supabase Client ───────────────────────────────────────────
vi.mock('./services/supabaseClient', () => ({
    supabase: {
        auth: {
            getSession: vi.fn().mockResolvedValue({ data: { session: null } }),
            onAuthStateChange: vi.fn().mockReturnValue({ data: { subscription: { unsubscribe: vi.fn() } } }),
            signInWithPassword: vi.fn(),
            signUp: vi.fn(),
            signOut: vi.fn(),
        },
        from: vi.fn().mockReturnValue({
            select: vi.fn().mockReturnValue({
                eq: vi.fn().mockReturnValue({
                    single: vi.fn().mockResolvedValue({ data: null, error: null }),
                }),
            }),
        }),
    },
}));

// ─── Mock Socket Service ────────────────────────────────────────────
vi.mock('./services/socket', () => ({
    socketService: {
        connect: vi.fn(),
        disconnect: vi.fn(),
        onMessage: vi.fn().mockReturnValue(vi.fn()),
        onConnect: vi.fn().mockReturnValue(vi.fn()),
        onDisconnect: vi.fn().mockReturnValue(vi.fn()),
        isConnected: vi.fn().mockReturnValue(false),
    },
    WebSocketMessage: {},
}));

// ─── Mock API Service ───────────────────────────────────────────────
vi.mock('./services/api', () => ({
    getCameras: vi.fn().mockResolvedValue([]),
    getCamera: vi.fn(),
    createCamera: vi.fn().mockResolvedValue({ status: 'ok', id: 'CAM-001' }),
    updateCamera: vi.fn().mockResolvedValue({ status: 'ok' }),
    deleteCamera: vi.fn().mockResolvedValue({ status: 'ok' }),
    validateStreamUrl: vi.fn().mockResolvedValue({ valid: true, message: 'OK', url: '' }),
    checkCameraHealth: vi.fn(),
    getIncidents: vi.fn().mockResolvedValue([]),
    resolveIncident: vi.fn().mockResolvedValue({ status: 'ok' }),
    getUsers: vi.fn().mockResolvedValue([]),
    updateUserRole: vi.fn().mockResolvedValue({ status: 'ok' }),
    getSettings: vi.fn(),
    updateSettings: vi.fn(),
    getHourlyTraffic: vi.fn().mockResolvedValue([]),
    getAnalytics: vi.fn(),
    getStatus: vi.fn(),
    healthCheck: vi.fn(),
    triggerTestEmergency: vi.fn().mockResolvedValue({ status: 'ok', dispatch: { id: 'D-001' } }),
    setAllSignalsStatus: vi.fn().mockResolvedValue({ status: 'ok', count: 3, signal_status: 'RED' }),
    setAllSignalsAuto: vi.fn().mockResolvedValue({ status: 'ok', count: 3 }),
}));

// ─── Mock localStorage ─────────────────────────────────────────────
const localStorageMock = (() => {
    let store: Record<string, string> = {};
    return {
        getItem: vi.fn((key: string) => store[key] || null),
        setItem: vi.fn((key: string, value: string) => { store[key] = value; }),
        removeItem: vi.fn((key: string) => { delete store[key]; }),
        clear: vi.fn(() => { store = {}; }),
    };
})();

Object.defineProperty(globalThis, 'localStorage', { value: localStorageMock });

// ─── Mock window.Notification ───────────────────────────────────────
Object.defineProperty(globalThis, 'Notification', {
    value: { permission: 'default', requestPermission: vi.fn().mockResolvedValue('granted') },
    writable: true,
});

// ─── Mock AudioContext ──────────────────────────────────────────────
Object.defineProperty(globalThis, 'AudioContext', {
    value: vi.fn().mockImplementation(() => ({
        state: 'running',
        resume: vi.fn(),
        createOscillator: vi.fn().mockReturnValue({
            connect: vi.fn(),
            start: vi.fn(),
            stop: vi.fn(),
            frequency: { setValueAtTime: vi.fn(), linearRampToValueAtTime: vi.fn() },
            type: 'sine',
        }),
        createGain: vi.fn().mockReturnValue({
            connect: vi.fn(),
            gain: { setValueAtTime: vi.fn(), exponentialRampToValueAtTime: vi.fn() },
        }),
        destination: {},
        currentTime: 0,
    })),
    writable: true,
});

// ─── Export mocks for use in tests ──────────────────────────────────
export { mockNavigate };

// ─── Mock ResizeObserver for Leaflet maps ───────────────────────────
class ResizeObserverMock {
    observe() { }
    unobserve() { }
    disconnect() { }
}
globalThis.ResizeObserver = ResizeObserverMock as any;
