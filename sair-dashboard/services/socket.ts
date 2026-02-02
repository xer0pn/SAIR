/**
 * WebSocket Service - Real-time updates from SAIR backend
 */

type MessageHandler = (message: WebSocketMessage) => void;
type ConnectionHandler = () => void;

export interface WebSocketMessage {
    type: string;
    data?: unknown;
}

class WebSocketService {
    private ws: WebSocket | null = null;
    private messageHandlers: MessageHandler[] = [];
    private connectHandlers: ConnectionHandler[] = [];
    private disconnectHandlers: ConnectionHandler[] = [];
    private reconnectTimeout: ReturnType<typeof setTimeout> | null = null;
    private pingInterval: ReturnType<typeof setInterval> | null = null;
    private reconnectAttempts = 0;
    private maxReconnectAttempts = 10;
    private baseReconnectDelay = 1000;

    connect(): void {
        if (this.ws?.readyState === WebSocket.OPEN) return;

        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const host = window.location.host;
        const wsUrl = `${protocol}//${host}/ws`;

        try {
            this.ws = new WebSocket(wsUrl);

            this.ws.onopen = () => {
                console.log('[WebSocket] Connected');
                this.reconnectAttempts = 0;
                this.startPingInterval();
                this.connectHandlers.forEach(h => h());
            };

            this.ws.onmessage = (event) => {
                try {
                    const message: WebSocketMessage = JSON.parse(event.data);
                    this.messageHandlers.forEach(h => h(message));
                } catch (error) {
                    console.error('[WebSocket] Parse error:', error);
                }
            };

            this.ws.onclose = () => {
                console.log('[WebSocket] Disconnected');
                this.stopPingInterval();
                this.disconnectHandlers.forEach(h => h());
                this.scheduleReconnect();
            };

            this.ws.onerror = (error) => {
                console.error('[WebSocket] Error:', error);
            };
        } catch (error) {
            console.error('[WebSocket] Connection failed:', error);
            this.scheduleReconnect();
        }
    }

    disconnect(): void {
        this.stopPingInterval();
        if (this.reconnectTimeout) {
            clearTimeout(this.reconnectTimeout);
            this.reconnectTimeout = null;
        }
        if (this.ws) {
            this.ws.close();
            this.ws = null;
        }
    }

    onMessage(handler: MessageHandler): () => void {
        this.messageHandlers.push(handler);
        return () => {
            this.messageHandlers = this.messageHandlers.filter(h => h !== handler);
        };
    }

    onConnect(handler: ConnectionHandler): () => void {
        this.connectHandlers.push(handler);
        return () => {
            this.connectHandlers = this.connectHandlers.filter(h => h !== handler);
        };
    }

    onDisconnect(handler: ConnectionHandler): () => void {
        this.disconnectHandlers.push(handler);
        return () => {
            this.disconnectHandlers = this.disconnectHandlers.filter(h => h !== handler);
        };
    }

    isConnected(): boolean {
        return this.ws?.readyState === WebSocket.OPEN;
    }

    private sendPing(): void {
        if (this.ws?.readyState === WebSocket.OPEN) {
            this.ws.send(JSON.stringify({ type: 'ping' }));
        }
    }

    private startPingInterval(): void {
        this.stopPingInterval();
        this.pingInterval = setInterval(() => this.sendPing(), 20000);
    }

    private stopPingInterval(): void {
        if (this.pingInterval) {
            clearInterval(this.pingInterval);
            this.pingInterval = null;
        }
    }

    private scheduleReconnect(): void {
        if (this.reconnectAttempts >= this.maxReconnectAttempts) {
            console.error('[WebSocket] Max reconnection attempts reached');
            return;
        }

        const delay = this.baseReconnectDelay * Math.pow(2, this.reconnectAttempts);
        this.reconnectAttempts++;

        console.log(`[WebSocket] Reconnecting in ${delay}ms (attempt ${this.reconnectAttempts})`);

        this.reconnectTimeout = setTimeout(() => this.connect(), delay);
    }
}

export const socketService = new WebSocketService();
