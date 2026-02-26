/**
 * test_notifications_utils.test.tsx — TC-FN01 to TC-FN10
 * Tests for utils/notifications.ts
 * Requirements: NF-R1 (Usability), User-FR6 (Incident Notifications)
 */
import { describe, it, expect, beforeEach, vi } from 'vitest';

// We need to import the actual module (not mocked) for these utility tests
// Clear the localStorage mock before each test
beforeEach(() => {
    localStorage.clear();
    (localStorage.getItem as ReturnType<typeof vi.fn>).mockClear();
    (localStorage.setItem as ReturnType<typeof vi.fn>).mockClear();
});

// Import after setup so mocks are in place
import {
    getSettings,
    saveSettings,
    isNotificationEnabled,
    isSoundEnabled,
    getSeverityToastConfig,
} from '../utils/notifications';
import { IncidentSeverity } from '../types';

describe('Notification Utilities — NF-R1 Usability', () => {

    // TC-FN01
    it('TC-FN01: getSettings returns defaults when localStorage is empty', () => {
        (localStorage.getItem as ReturnType<typeof vi.fn>).mockReturnValue(null);
        const settings = getSettings();
        expect(settings.notifications).toBe(true);
        expect(settings.soundAlerts).toBe(true);
        expect(settings.aiSensitivity).toBe(85);
        expect(settings.autoArchive).toBe(false);
        expect(settings.darkMode).toBe(true);
    });

    // TC-FN02
    it('TC-FN02: getSettings loads saved settings from localStorage', () => {
        const saved = JSON.stringify({
            notifications: false,
            soundAlerts: false,
            aiSensitivity: 70,
            autoArchive: true,
            darkMode: false,
        });
        (localStorage.getItem as ReturnType<typeof vi.fn>).mockReturnValue(saved);
        const settings = getSettings();
        expect(settings.notifications).toBe(false);
        expect(settings.aiSensitivity).toBe(70);
    });

    // TC-FN03
    it('TC-FN03: saveSettings merges partial updates', () => {
        (localStorage.getItem as ReturnType<typeof vi.fn>).mockReturnValue(null);
        saveSettings({ notifications: false });
        expect(localStorage.setItem).toHaveBeenCalledWith(
            'sair_settings',
            expect.stringContaining('"notifications":false')
        );
    });
});

describe('Notification Toggles — User-FR6', () => {

    // TC-FN04
    it('TC-FN04: isNotificationEnabled returns true when enabled', () => {
        const saved = JSON.stringify({ notifications: true, soundAlerts: true, aiSensitivity: 85, autoArchive: false, darkMode: true });
        (localStorage.getItem as ReturnType<typeof vi.fn>).mockReturnValue(saved);
        expect(isNotificationEnabled()).toBe(true);
    });

    // TC-FN05
    it('TC-FN05: isNotificationEnabled returns false when disabled', () => {
        const saved = JSON.stringify({ notifications: false, soundAlerts: true, aiSensitivity: 85, autoArchive: false, darkMode: true });
        (localStorage.getItem as ReturnType<typeof vi.fn>).mockReturnValue(saved);
        expect(isNotificationEnabled()).toBe(false);
    });

    // TC-FN06
    it('TC-FN06: isSoundEnabled reads the soundAlerts setting', () => {
        const saved = JSON.stringify({ notifications: true, soundAlerts: true, aiSensitivity: 85, autoArchive: false, darkMode: true });
        (localStorage.getItem as ReturnType<typeof vi.fn>).mockReturnValue(saved);
        expect(isSoundEnabled()).toBe(true);
    });
});

describe('Toast Configuration by Severity — User-FR6', () => {

    // TC-FN07
    it('TC-FN07: getSeverityToastConfig LOW returns info type, no sound, no push', () => {
        const config = getSeverityToastConfig(IncidentSeverity.LOW);
        expect(config.type).toBe('info');
        expect(config.playSound).toBe(false);
        expect(config.pushNotification).toBe(false);
    });

    // TC-FN08
    it('TC-FN08: getSeverityToastConfig MEDIUM returns warn type, no sound', () => {
        const config = getSeverityToastConfig(IncidentSeverity.MEDIUM);
        expect(config.type).toBe('warn');
        expect(config.playSound).toBe(false);
    });

    // TC-FN09
    it('TC-FN09: getSeverityToastConfig HIGH returns warn type with sound', () => {
        const config = getSeverityToastConfig(IncidentSeverity.HIGH);
        expect(config.type).toBe('warn');
        expect(config.playSound).toBe(true);
        expect(config.pushNotification).toBe(false);
    });

    // TC-FN10
    it('TC-FN10: getSeverityToastConfig CRITICAL returns error type with sound and push', () => {
        const config = getSeverityToastConfig(IncidentSeverity.CRITICAL);
        expect(config.type).toBe('error');
        expect(config.playSound).toBe(true);
        expect(config.pushNotification).toBe(true);
    });
});
