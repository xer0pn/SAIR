/**
 * SAIR - ESP32 Controller Firmware (WebSocket Version)
 * Receives detection results via WebSocket and controls OLED display.
 *
 * Hardware:
 * - ESP32 DevKit
 * - SSD1306 OLED Display (128x64, I2C)
 *
 * Libraries required:
 * - WebSockets (by Markus Sattler)
 * - ArduinoJson (by Benoit Blanchon)
 * - U8g2 (by oliver)
 */

#include <ArduinoJson.h>
#include <U8g2lib.h>
#include <WebSocketsClient.h>
#include <WiFi.h>

// -----------------------
// WiFi settings
// -----------------------
const char *ssid = "1";                      // ← Hotspot SSID
const char *password = "MaM76277627MaM";     // ← Hotspot Password

// -----------------------
// Device Configuration
// -----------------------
const char* assigned_camera = "CAM-CAMERA1"; // ← Matches 'cars1.mp4' in DB

// -----------------------
// WebSocket
// -----------------------
WebSocketsClient webSocket;
const char* ws_host = "192.168.100.223"; // ← Laptop IP on hotspot "1"
const uint16_t ws_port = 8081;         // ← backend is on 8081
const char* ws_path = "/ws";

// -----------------------
// U8G2 Display (I2C)
// -----------------------
// Standard ESP32 I2C: SDA=21, SCL=22
U8G2_SSD1306_128X64_NONAME_F_HW_I2C u8g2(U8G2_R0, /* reset=*/U8X8_PIN_NONE);

// -----------------------
// Lane states
// -----------------------
#define STATE_NORMAL 0
#define STATE_DANGER 1

int laneState[3] = {STATE_NORMAL, STATE_NORMAL, STATE_NORMAL};

// For blinking animation
bool blinkState = true;
unsigned long lastBlink = 0;
const int blinkInterval = 500;

// -----------------------
// Draw arrow for one lane
// -----------------------
void drawArrow(int x, int y) {
  u8g2.drawLine(x, y, x, y - 10);
  u8g2.drawLine(x, y - 10, x - 4, y - 6);
  u8g2.drawLine(x, y - 10, x + 4, y - 6);
}

// -----------------------
// Draw "X" danger icon
// -----------------------
void drawDangerX(int x, int y) {
  u8g2.drawLine(x - 4, y - 4, x + 4, y + 4);
  u8g2.drawLine(x + 4, y - 4, x - 4, y + 4);
}

// -----------------------
// Draw all lanes
// -----------------------
void drawLanes() {
  u8g2.clearBuffer();

  // Draw Title
  u8g2.setFont(u8g2_font_6x10_tf);
  u8g2.drawStr(0, 10, "SAIR - PRODUCTION");
  
  // Link status indicator
  if (webSocket.isConnected()) {
    u8g2.drawStr(95, 10, "LINK");
  } else {
    u8g2.drawStr(95, 10, "OFF");
  }
  
  u8g2.drawLine(0, 12, 128, 12);

  // Lane positions
  int laneX[3] = {28, 64, 100};
  int laneY = 42;

  for (int i = 0; i < 3; i++) {

    if (laneState[i] == 0) {
      // Normal arrow (blink)
      if (blinkState)
        drawArrow(laneX[i], laneY);
    } else {
      // Danger state (blink)
      if (blinkState)
        drawDangerX(laneX[i], laneY);
    }

    // Draw separator line between lanes
    if (i < 2)
      u8g2.drawLine(laneX[i] + 18, 14, laneX[i] + 18, 55);
  }

  u8g2.sendBuffer();
}

// -----------------------
// When WebSocket receives a message
// -----------------------
void webSocketEvent(WStype_t type, uint8_t *payload, size_t length) {

  switch (type) {
  case WStype_DISCONNECTED:
    Serial.printf("[WSc] Disconnected!\n");
    break;

  case WStype_CONNECTED:
    Serial.printf("[WSc] Connected to: %s\n", payload);
    break;

    case WStype_TEXT: {
      Serial.printf("[WSc] Message received: %s\n", payload);

      DynamicJsonDocument doc(1024);
      DeserializationError err = deserializeJson(doc, payload);
      
      if (!err) {
        // --- Filter by Camera ID ---
        const char* msg_camera = doc["camera_id"];
        if (msg_camera) {
          // Robust comparison (case-insensitive if needed)
          if (assigned_camera && strcasecmp(msg_camera, assigned_camera) != 0) {
            Serial.printf("[DEBUG] Ignoring message for OTHER camera: %s (I am: %s)\n", msg_camera, assigned_camera);
            return;
          }
        } else if (!doc.containsKey("lane")) {
          // Ignore dashboard messages that don't have lane data
          Serial.println("[DEBUG] Ignoring dashboard-only event (no lane info)");
          return;
        }

        int lane   = doc["lane"];
        String st  = doc["status"];

        if (lane >= 1 && lane <= 3) {
          if (st == "danger") {
            laneState[lane-1] = STATE_DANGER; 
            Serial.printf("[WSc] Lane %d -> DANGER (X)\n", lane);
          } else if (st == "normal") {
            laneState[lane-1] = STATE_NORMAL;
            Serial.printf("[WSc] Lane %d -> NORMAL (Arrow)\n", lane);
          }
        } else {
          Serial.printf("[DEBUG] Invalid lane index received: %d (Expected 1-3)\n", lane);
        }
      } else {
        Serial.printf("[WSc] JSON Parse failed: %s\n", err.c_str());
      }
      break;
    }

  case WStype_BIN:
    Serial.printf("[WSc] Received binary, length: %u\n", length);
    break;

  case WStype_ERROR:
    Serial.printf("[WSc] Error occurred!\n");
    break;
  }
}

// -----------------------
// Setup
// -----------------------
void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println("\nSAIR Controller Starting...");

  // Init Display
  u8g2.begin();
  u8g2.clearBuffer();
  u8g2.setFont(u8g2_font_6x10_tf);
  u8g2.drawStr(0, 10, "Connecting WiFi...");
  u8g2.sendBuffer();

  // WiFi
  WiFi.begin(ssid, password);
  Serial.print("Connecting to WiFi");

  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 30) {
    Serial.print(".");
    delay(600);
    attempts++;
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\nWiFi connected!");
    Serial.print("IP Address: ");
    Serial.println(WiFi.localIP());

    u8g2.clearBuffer();
    u8g2.drawStr(0, 10, "WiFi Connected");
    u8g2.drawStr(0, 25, WiFi.localIP().toString().c_str());
    u8g2.sendBuffer();
    delay(2000);
  } else {
    Serial.println("\nWiFi connection failed!");
    u8g2.clearBuffer();
    u8g2.drawStr(0, 10, "WiFi FAILED!");
    u8g2.sendBuffer();
  }

  // WebSocket connect
  webSocket.begin(ws_host, ws_port, ws_path);
  webSocket.onEvent(webSocketEvent);
  webSocket.setReconnectInterval(2000);
}

// -----------------------
// Loop
// -----------------------
void loop() {
  webSocket.loop();

  // Blink animation
  unsigned long now = millis();
  if (now - lastBlink > blinkInterval) {
    blinkState = !blinkState;
    lastBlink = now;
  }

  drawLanes();
}
