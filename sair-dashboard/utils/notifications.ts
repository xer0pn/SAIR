import { IncidentSeverity } from '../types';

const SETTINGS_KEY = 'sair_settings';

interface AppSettings {
  notifications: boolean;
  soundAlerts: boolean;
  aiSensitivity: number;
  autoArchive: boolean;
  darkMode: boolean;
}

export function getSettings(): AppSettings {
  try {
    const stored = localStorage.getItem(SETTINGS_KEY);
    if (stored) {
      return JSON.parse(stored);
    }
  } catch (e) {
    console.error('Failed to load settings:', e);
  }
  return {
    notifications: true,
    soundAlerts: true,
    aiSensitivity: 85,
    autoArchive: false,
    darkMode: true
  };
}

export function saveSettings(settings: Partial<AppSettings>): void {
  try {
    const current = getSettings();
    const updated = { ...current, ...settings };
    localStorage.setItem(SETTINGS_KEY, JSON.stringify(updated));
  } catch (e) {
    console.error('Failed to save settings:', e);
  }
}

export function isNotificationEnabled(): boolean {
  return getSettings().notifications;
}

export function isSoundEnabled(): boolean {
  return getSettings().soundAlerts;
}

export async function requestNotificationPermission(): Promise<boolean> {
  if (!('Notification' in window)) {
    console.warn('This browser does not support notifications');
    return false;
  }

  if (Notification.permission === 'granted') {
    return true;
  }

  if (Notification.permission !== 'denied') {
    const permission = await Notification.requestPermission();
    return permission === 'granted';
  }

  return false;
}

export function getNotificationPermissionStatus(): 'granted' | 'denied' | 'default' | 'unsupported' {
  if (!('Notification' in window)) {
    return 'unsupported';
  }
  return Notification.permission;
}

export function showPushNotification(
  title: string,
  body: string,
  options?: {
    icon?: string;
    tag?: string;
    requireInteraction?: boolean;
  }
): Notification | null {
  if (!isNotificationEnabled()) {
    return null;
  }

  if (Notification.permission !== 'granted') {
    return null;
  }

  try {
    const notification = new Notification(title, {
      body,
      icon: options?.icon || '/logo.png',
      tag: options?.tag,
      requireInteraction: options?.requireInteraction || false,
      silent: false
    });

    notification.onclick = () => {
      window.focus();
      notification.close();
    };

    return notification;
  } catch (e) {
    console.error('Failed to show push notification:', e);
    return null;
  }
}

let audioContext: AudioContext | null = null;

function getAudioContext(): AudioContext {
  if (!audioContext) {
    audioContext = new (window.AudioContext || (window as any).webkitAudioContext)();
  }
  return audioContext;
}

export function playAlertSound(severity: IncidentSeverity): void {
  if (!isSoundEnabled()) {
    return;
  }

  try {
    const ctx = getAudioContext();
    
    if (ctx.state === 'suspended') {
      ctx.resume();
    }

    const oscillator = ctx.createOscillator();
    const gainNode = ctx.createGain();

    oscillator.connect(gainNode);
    gainNode.connect(ctx.destination);

    switch (severity) {
      case IncidentSeverity.LOW:
        oscillator.frequency.setValueAtTime(440, ctx.currentTime);
        oscillator.type = 'sine';
        gainNode.gain.setValueAtTime(0.1, ctx.currentTime);
        gainNode.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.2);
        oscillator.start(ctx.currentTime);
        oscillator.stop(ctx.currentTime + 0.2);
        break;

      case IncidentSeverity.MEDIUM:
        oscillator.frequency.setValueAtTime(523.25, ctx.currentTime);
        oscillator.type = 'sine';
        gainNode.gain.setValueAtTime(0.15, ctx.currentTime);
        oscillator.start(ctx.currentTime);
        oscillator.stop(ctx.currentTime + 0.15);
        setTimeout(() => {
          const osc2 = ctx.createOscillator();
          const gain2 = ctx.createGain();
          osc2.connect(gain2);
          gain2.connect(ctx.destination);
          osc2.frequency.setValueAtTime(659.25, ctx.currentTime);
          osc2.type = 'sine';
          gain2.gain.setValueAtTime(0.15, ctx.currentTime);
          osc2.start(ctx.currentTime);
          osc2.stop(ctx.currentTime + 0.15);
        }, 200);
        break;

      case IncidentSeverity.HIGH:
        playUrgentBeep(ctx, 880, 0.2, 0);
        playUrgentBeep(ctx, 880, 0.2, 150);
        playUrgentBeep(ctx, 1100, 0.3, 300);
        break;

      case IncidentSeverity.CRITICAL:
        playSiren(ctx);
        break;
    }
  } catch (e) {
    console.error('Failed to play alert sound:', e);
  }
}

function playUrgentBeep(ctx: AudioContext, freq: number, duration: number, delay: number): void {
  const oscillator = ctx.createOscillator();
  const gainNode = ctx.createGain();

  oscillator.connect(gainNode);
  gainNode.connect(ctx.destination);

  oscillator.frequency.setValueAtTime(freq, ctx.currentTime + delay / 1000);
  oscillator.type = 'square';
  gainNode.gain.setValueAtTime(0.15, ctx.currentTime + delay / 1000);
  gainNode.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + delay / 1000 + duration);

  oscillator.start(ctx.currentTime + delay / 1000);
  oscillator.stop(ctx.currentTime + delay / 1000 + duration);
}

function playSiren(ctx: AudioContext): void {
  const duration = 1.5;
  const oscillator = ctx.createOscillator();
  const gainNode = ctx.createGain();

  oscillator.connect(gainNode);
  gainNode.connect(ctx.destination);

  oscillator.type = 'sawtooth';
  
  const startTime = ctx.currentTime;
  oscillator.frequency.setValueAtTime(400, startTime);
  
  for (let i = 0; i < 3; i++) {
    oscillator.frequency.linearRampToValueAtTime(800, startTime + (i * 0.5) + 0.25);
    oscillator.frequency.linearRampToValueAtTime(400, startTime + (i * 0.5) + 0.5);
  }

  gainNode.gain.setValueAtTime(0.12, startTime);
  gainNode.gain.exponentialRampToValueAtTime(0.01, startTime + duration);

  oscillator.start(startTime);
  oscillator.stop(startTime + duration);
}

export function testSound(): void {
  playAlertSound(IncidentSeverity.HIGH);
}

export function testNotification(): void {
  showPushNotification(
    'Test Incident Notification',
    'This is a test notification for road disruption alerts.',
    { tag: 'test-notification' }
  );
}

export interface ToastConfig {
  type: 'info' | 'warn' | 'error' | 'success';
  icon: string;
  iconColor: string;
  autoClose: number;
  playSound: boolean;
  pushNotification: boolean;
  className?: string;
}

export function getSeverityToastConfig(severity: IncidentSeverity): ToastConfig {
  switch (severity) {
    case IncidentSeverity.LOW:
      return {
        type: 'info',
        icon: 'info',
        iconColor: 'text-blue-400',
        autoClose: 4000,
        playSound: false,
        pushNotification: false,
        className: 'bg-blue-500/10 border-blue-500/20'
      };
    case IncidentSeverity.MEDIUM:
      return {
        type: 'warn',
        icon: 'alert',
        iconColor: 'text-yellow-400',
        autoClose: 5000,
        playSound: false,
        pushNotification: false
      };
    case IncidentSeverity.HIGH:
      return {
        type: 'warn',
        icon: 'alert',
        iconColor: 'text-orange-400',
        autoClose: 7000,
        playSound: true,
        pushNotification: false
      };
    case IncidentSeverity.CRITICAL:
      return {
        type: 'error',
        icon: 'siren',
        iconColor: 'text-red-400',
        autoClose: 10000,
        playSound: true,
        pushNotification: true
      };
    default:
      return {
        type: 'warn',
        icon: 'alert',
        iconColor: 'text-yellow-400',
        autoClose: 5000,
        playSound: false,
        pushNotification: false
      };
  }
}
