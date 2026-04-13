/**
 * SAIR - ESP32 Controller Firmware (USB Serial Mode)
 * Reads lane status JSON from USB serial → updates OLED.
 *
 * WHY THIS APPROACH:
 * WiFi scan shows 0 networks — antenna may be damaged or blocked.
 * USB cable is already connected for flashing, so we use it for data too.
 * No network needed. Backend writes JSON to /dev/cu.usbserial-0001.
 *
 * Protocol (newline-terminated JSON):
 *   {"camera_id":"CAM-CAMERA1","lane":1,"status":"danger"}
 *   {"camera_id":"CAM-CAMERA1","lane":2,"status":"normal"}
 *   {"camera_id":"CAM-CAMERA1","lane":"ALL","status":"normal"}  // reset all
 *
 * Hardware:
 * - ESP32 DevKit
 * - SSD1306 OLED Display (128x64, I2C, SDA=21, SCL=22)
 * - Traffic Light Module (R=GPIO25, Y=GPIO26, G=GPIO27, GND=GND)
 *
 * Libraries: ArduinoJson, U8g2
 */

#include <ArduinoJson.h>
#include <U8g2lib.h>
#include <Wire.h>

// -----------------------
// Config
// -----------------------
const char *camera_id = "CAM-CAMERA1";

// -----------------------
// Traffic Light Pins
// -----------------------
#define PIN_RED    25
#define PIN_YELLOW 26
#define PIN_GREEN  27

// -----------------------
// Display
// -----------------------
U8G2_SSD1306_128X64_NONAME_F_HW_I2C u8g2(U8G2_R0, U8X8_PIN_NONE);

// -----------------------
// Lane state
// -----------------------
#define STATE_NORMAL 0
#define STATE_DANGER 1
int laneState[3] = {STATE_NORMAL, STATE_NORMAL, STATE_NORMAL};

// Blink
bool          blinkState    = true;
unsigned long lastBlink     = 0;
const int     blinkInterval = 500;

// Last update time
unsigned long lastUpdate = 0;

// -----------------------
// Traffic Light Control
// -----------------------
void setTrafficLight(bool red, bool yellow, bool green) {
  digitalWrite(PIN_RED,    red    ? HIGH : LOW);
  digitalWrite(PIN_YELLOW, yellow ? HIGH : LOW);
  digitalWrite(PIN_GREEN,  green  ? HIGH : LOW);
}

void updateTrafficLight() {
  // If ANY lane is in danger → red
  bool anyDanger = false;
  for (int i = 0; i < 3; i++) {
    if (laneState[i] == STATE_DANGER) { anyDanger = true; break; }
  }

  if (anyDanger) {
    // Red solid, yellow blinks with blinkState, green off
    setTrafficLight(true, blinkState, false);
  } else {
    // All clear → green only
    setTrafficLight(false, false, true);
  }
}

// -----------------------
// Draw helpers
// -----------------------
void drawArrow(int x, int y) {
  u8g2.drawLine(x, y, x, y - 10);
  u8g2.drawLine(x, y - 10, x - 4, y - 6);
  u8g2.drawLine(x, y - 10, x + 4, y - 6);
}

void drawDangerX(int x, int y) {
  u8g2.drawLine(x - 4, y - 4, x + 4, y + 4);
  u8g2.drawLine(x + 4, y - 4, x - 4, y + 4);
}

void drawLanes() {
  u8g2.clearBuffer();
  u8g2.setFont(u8g2_font_6x10_tf);
  u8g2.drawStr(0, 10, "SAIR");

  // Show time since last update
  unsigned long sec = (millis() - lastUpdate) / 1000;
  if (lastUpdate == 0) {
    u8g2.drawStr(55, 10, "Waiting...");
  } else {
    char buf[20];
    snprintf(buf, sizeof(buf), "+%lus", sec);
    u8g2.drawStr(80, 10, buf);
  }

  u8g2.drawLine(0, 12, 128, 12);

  int laneX[3] = {28, 64, 100};
  int laneY    = 44;

  for (int i = 0; i < 3; i++) {
    if (laneState[i] == STATE_NORMAL) {
      if (blinkState) drawArrow(laneX[i], laneY);
    } else {
      // Always draw X when danger (no blink — more visible)
      drawDangerX(laneX[i], laneY);
    }
    if (i < 2)
      u8g2.drawLine(laneX[i] + 18, 14, laneX[i] + 18, 58);
  }

  // Lane labels
  u8g2.setFont(u8g2_font_5x7_tf);
  u8g2.drawStr(23, 62, "L1");
  u8g2.drawStr(59, 62, "L2");
  u8g2.drawStr(95, 62, "L3");

  u8g2.sendBuffer();
}

// -----------------------
// Process one JSON line
// -----------------------
void processLine(const String &line) {
  if (line.length() < 5) return;

  DynamicJsonDocument doc(256);
  DeserializationError err = deserializeJson(doc, line);
  if (err) {
    Serial.printf("[ERR] JSON: %s\n", err.c_str());
    return;
  }

  // Filter by camera_id if present
  if (doc.containsKey("camera_id")) {
    const char *cam = doc["camera_id"];
    if (cam && strcmp(cam, camera_id) != 0) {
      return; // Not for us
    }
  }

  const char *status = doc["status"] | "normal";

  // Check for ALL lanes reset
  if (doc["lane"].is<const char*>()) {
    const char *laneStr = doc["lane"];
    if (strcmp(laneStr, "ALL") == 0) {
      for (int i = 0; i < 3; i++) laneState[i] = STATE_NORMAL;
      lastUpdate = millis();
      Serial.println("[OK] ALL lanes -> NORMAL");
      return;
    }
  }

  // Handle signal phase command: {"signal":"GREEN/YELLOW/RED"}
  if (doc.containsKey("signal")) {
    const char *sig = doc["signal"];
    if (strcmp(sig, "GREEN") == 0) {
      setTrafficLight(false, false, true);
      Serial.println("[OK] Signal -> GREEN");
    } else if (strcmp(sig, "YELLOW") == 0) {
      setTrafficLight(false, true, false);
      Serial.println("[OK] Signal -> YELLOW");
    } else if (strcmp(sig, "RED") == 0) {
      setTrafficLight(true, false, false);
      Serial.println("[OK] Signal -> RED");
    }
    return;
  }

  int lane = doc["lane"] | 0;
  if (lane >= 1 && lane <= 3) {
    int newState = (strcmp(status, "blocked") == 0 || strcmp(status, "danger") == 0)
                   ? STATE_DANGER : STATE_NORMAL;
    laneState[lane - 1] = newState;
    lastUpdate = millis();
    Serial.printf("[OK] Lane %d -> %s\n", lane,
                  newState == STATE_DANGER ? "DANGER" : "normal");
  }
}

// -----------------------
// Setup
// -----------------------
void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n=== SAIR Controller (USB Serial) ===");
  Serial.println("Ready. Send JSON lines like:");
  Serial.println("  {\"camera_id\":\"CAM-CAMERA1\",\"lane\":1,\"status\":\"danger\"}");
  Serial.println("  {\"camera_id\":\"CAM-CAMERA1\",\"lane\":\"ALL\",\"status\":\"normal\"}");

  pinMode(PIN_RED,    OUTPUT);
  pinMode(PIN_YELLOW, OUTPUT);
  pinMode(PIN_GREEN,  OUTPUT);
  setTrafficLight(false, false, true); // Start green

  u8g2.begin();
  u8g2.clearBuffer();
  u8g2.setFont(u8g2_font_6x10_tf);
  u8g2.drawStr(0, 10, "SAIR Ready");
  u8g2.drawStr(0, 25, "USB Serial Mode");
  u8g2.drawStr(0, 40, "Waiting for data...");
  u8g2.sendBuffer();
  delay(1500);
}

// -----------------------
// Loop
// -----------------------
void loop() {
  // Read serial line
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    line.trim();
    if (line.length() > 0) {
      processLine(line);
    }
  }

  // Blink
  unsigned long now = millis();
  if (now - lastBlink > blinkInterval) {
    blinkState = !blinkState;
    lastBlink  = now;
  }

  drawLanes();
  delay(20);
}
