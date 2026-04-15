/**
 * SAIR - ESP32 Hardware Test (OLED ONLY)
 * Use this to verify your OLED display and lane graphics.
 * No WiFi or WebSockets required.
 *
 * Hardware:
 * - ESP32 DevKit
 * - SSD1306 OLED Display (128x64, I2C)
 */

#include <U8g2lib.h>
#include <Wire.h>

// -----------------------
// U8G2 Display (I2C)
// -----------------------
// Standard ESP32 I2C: SDA=21, SCL=22
U8G2_SSD1306_128X64_NONAME_F_HW_I2C u8g2(U8G2_R0, /* reset=*/ U8X8_PIN_NONE);

// -----------------------
// Lane states (0 = normal arrow, 1 = danger X)
// -----------------------
int laneState[3] = {0, 0, 0};

// For blinking animation
bool blinkState = true;
unsigned long lastBlink = 0;
const int blinkInterval = 500;

// Demo cycling
unsigned long lastDemoChange = 0;
int demoStep = 0;

// -----------------------
// Draw arrow for one lane
// -----------------------
void drawArrow(int x, int y) {
  u8g2.drawLine(x, y,   x, y - 10);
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
  u8g2.drawStr(0, 10, "SAIR - HARDWARE TEST");
  u8g2.drawLine(0, 12, 128, 12);

  // Lane positions
  int laneX[3] = {28, 64, 100};
  int laneY    = 42;

  for (int i = 0; i < 3; i++) {

    if (laneState[i] == 0) {
      // Normal arrow (blink)
      if (blinkState) drawArrow(laneX[i], laneY);
    } 
    else {
      // Danger state (blink)
      if (blinkState) drawDangerX(laneX[i], laneY);
    }

    // Draw separator line between lanes
    if (i < 2)
      u8g2.drawLine(laneX[i] + 18, 14, laneX[i] + 18, 55);
  }

  u8g2.setFont(u8g2_font_4x6_tf);
  u8g2.drawStr(0, 62, "Cycling Demo Status...");

  u8g2.sendBuffer();
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("SAIR OLED Hardware Test Starting...");

  // Init Display
  u8g2.begin();
}

void loop() {
  // Blink animation
  unsigned long now = millis();
  if (now - lastBlink > blinkInterval) {
    blinkState = !blinkState;
    lastBlink = now;
  }

  // Demo cycling: Change lane states every 2 seconds
  if (now - lastDemoChange > 2000) {
    lastDemoChange = now;
    demoStep = (demoStep + 1) % 4;
    
    switch(demoStep) {
      case 0: // All Normal
        laneState[0] = 0; laneState[1] = 0; laneState[2] = 0;
        break;
      case 1: // Lane 1 Danger
        laneState[0] = 1; laneState[1] = 0; laneState[2] = 0;
        break;
      case 2: // Lane 2 Danger
        laneState[0] = 1; laneState[1] = 1; laneState[2] = 0;
        break;
      case 3: // Lane 3 Danger
        laneState[0] = 0; laneState[1] = 0; laneState[2] = 1;
        break;
    }
    Serial.printf("Demo Step %d: L1=%d, L2=%d, L3=%d\n", 
                  demoStep, laneState[0], laneState[1], laneState[2]);
  }

  drawLanes();
}
