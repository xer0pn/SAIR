/**
 * SAIR - ESP32 Controller Firmware
 * Receives detection results and controls OLED display + traffic lights.
 *
 * Hardware:
 * - ESP32 DevKit
 * - SSD1306 OLED Display (128x64, I2C)
 * - Traffic Light LEDs (Red, Yellow, Green)
 *
 * Libraries required:
 * - Adafruit_SSD1306
 * - Adafruit_GFX
 * - ArduinoJson
 */

#include <WiFi.h>
#include <WebServer.h>
#include <ArduinoJson.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

// ============== CONFIGURATION ==============
// WiFi credentials - UPDATE THESE
const char* ssid = "YOUR_WIFI_SSID";
const char* password = "YOUR_WIFI_PASSWORD";

// Server port
const int serverPort = 80;

// ============== PIN DEFINITIONS ==============
// OLED Display (I2C)
#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define OLED_RESET -1
#define OLED_I2C_ADDRESS 0x3C

// Traffic Light LEDs
#define LED_RED_PIN 25
#define LED_YELLOW_PIN 26
#define LED_GREEN_PIN 27

// Buzzer (optional)
#define BUZZER_PIN 33

// ============== GLOBALS ==============
Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, OLED_RESET);
WebServer server(serverPort);

// Lane status (1=normal, 0=blocked)
int laneStatus[3] = {1, 1, 1};  // 3 lanes
bool accidentActive = false;
int accidentLane = 0;
float accidentConfidence = 0;
String lastUpdate = "";

// ============== DISPLAY FUNCTIONS ==============
void initDisplay() {
    if (!display.begin(SSD1306_SWITCHCAPVCC, OLED_I2C_ADDRESS)) {
        Serial.println("SSD1306 allocation failed");
        return;
    }
    display.clearDisplay();
    display.setTextSize(1);
    display.setTextColor(SSD1306_WHITE);
    display.setCursor(0, 0);
    display.println("SAIR Controller");
    display.println("Initializing...");
    display.display();
}

void updateDisplay() {
    display.clearDisplay();

    // Title
    display.setTextSize(1);
    display.setCursor(0, 0);
    display.println("SAIR - Lane Status");
    display.drawLine(0, 10, SCREEN_WIDTH, 10, SSD1306_WHITE);

    // Lane status display
    int laneWidth = SCREEN_WIDTH / 3;
    int laneTop = 15;
    int laneHeight = 35;

    for (int i = 0; i < 3; i++) {
        int x = i * laneWidth;

        // Draw lane border
        display.drawRect(x + 2, laneTop, laneWidth - 4, laneHeight, SSD1306_WHITE);

        // Lane number
        display.setTextSize(1);
        display.setCursor(x + laneWidth/2 - 6, laneTop + 2);
        display.print("L");
        display.print(i + 1);

        // Status indicator
        display.setTextSize(2);
        display.setCursor(x + laneWidth/2 - 6, laneTop + 14);

        if (laneStatus[i] == 1) {
            // Normal - Arrow up
            display.print("^");
        } else {
            // Blocked - X
            display.print("X");
        }
    }

    // Accident alert
    if (accidentActive) {
        display.fillRect(0, 52, SCREEN_WIDTH, 12, SSD1306_WHITE);
        display.setTextColor(SSD1306_BLACK);
        display.setTextSize(1);
        display.setCursor(2, 54);
        display.print("ACCIDENT L");
        display.print(accidentLane);
        display.print(" ");
        display.print((int)(accidentConfidence * 100));
        display.print("%");
        display.setTextColor(SSD1306_WHITE);
    } else {
        display.setTextSize(1);
        display.setCursor(0, 54);
        display.print("All Clear");
    }

    display.display();
}

void showStartupScreen() {
    display.clearDisplay();
    display.setTextSize(2);
    display.setCursor(20, 10);
    display.println("SAIR");
    display.setTextSize(1);
    display.setCursor(10, 35);
    display.println("Controller Ready");
    display.setCursor(10, 50);
    display.print("IP: ");
    display.println(WiFi.localIP());
    display.display();
    delay(2000);
}

// ============== LED CONTROL ==============
void initLEDs() {
    pinMode(LED_RED_PIN, OUTPUT);
    pinMode(LED_YELLOW_PIN, OUTPUT);
    pinMode(LED_GREEN_PIN, OUTPUT);
    pinMode(BUZZER_PIN, OUTPUT);

    // All off initially
    digitalWrite(LED_RED_PIN, LOW);
    digitalWrite(LED_YELLOW_PIN, LOW);
    digitalWrite(LED_GREEN_PIN, LOW);
    digitalWrite(BUZZER_PIN, LOW);

    // Test sequence
    digitalWrite(LED_RED_PIN, HIGH);
    delay(200);
    digitalWrite(LED_RED_PIN, LOW);
    digitalWrite(LED_YELLOW_PIN, HIGH);
    delay(200);
    digitalWrite(LED_YELLOW_PIN, LOW);
    digitalWrite(LED_GREEN_PIN, HIGH);
    delay(200);
    digitalWrite(LED_GREEN_PIN, LOW);
}

void updateLEDs() {
    if (accidentActive) {
        // Accident - Red light
        digitalWrite(LED_RED_PIN, HIGH);
        digitalWrite(LED_YELLOW_PIN, LOW);
        digitalWrite(LED_GREEN_PIN, LOW);
    } else {
        // Check if any lane blocked
        bool anyBlocked = false;
        for (int i = 0; i < 3; i++) {
            if (laneStatus[i] == 0) {
                anyBlocked = true;
                break;
            }
        }

        if (anyBlocked) {
            // Some lanes blocked - Yellow
            digitalWrite(LED_RED_PIN, LOW);
            digitalWrite(LED_YELLOW_PIN, HIGH);
            digitalWrite(LED_GREEN_PIN, LOW);
        } else {
            // All clear - Green
            digitalWrite(LED_RED_PIN, LOW);
            digitalWrite(LED_YELLOW_PIN, LOW);
            digitalWrite(LED_GREEN_PIN, HIGH);
        }
    }
}

void alertBuzzer() {
    // Short beep pattern for new accident
    for (int i = 0; i < 3; i++) {
        digitalWrite(BUZZER_PIN, HIGH);
        delay(100);
        digitalWrite(BUZZER_PIN, LOW);
        delay(100);
    }
}

// ============== HTTP HANDLERS ==============
void handleRoot() {
    String html = "<html><head><title>SAIR Controller</title></head><body>";
    html += "<h1>SAIR Controller</h1>";
    html += "<p>Status: " + String(accidentActive ? "ACCIDENT DETECTED" : "Normal") + "</p>";
    html += "<p>Lane Status: ";
    for (int i = 0; i < 3; i++) {
        html += "L" + String(i+1) + "=" + String(laneStatus[i] ? "OK" : "BLOCKED") + " ";
    }
    html += "</p>";
    html += "<p>Last Update: " + lastUpdate + "</p>";
    html += "</body></html>";

    server.send(200, "text/html", html);
}

void handleStatus() {
    StaticJsonDocument<256> doc;
    doc["accident"] = accidentActive;
    doc["accident_lane"] = accidentLane;
    doc["confidence"] = accidentConfidence;

    JsonArray lanes = doc.createNestedArray("lanes");
    for (int i = 0; i < 3; i++) {
        lanes.add(laneStatus[i]);
    }

    doc["last_update"] = lastUpdate;

    String response;
    serializeJson(doc, response);
    server.send(200, "application/json", response);
}

void handleStatusUpdate() {
    if (server.hasArg("plain")) {
        String body = server.arg("plain");
        StaticJsonDocument<512> doc;
        DeserializationError error = deserializeJson(doc, body);

        if (error) {
            server.send(400, "application/json", "{\"error\":\"Invalid JSON\"}");
            return;
        }

        bool wasAccident = accidentActive;

        // Update accident status
        if (doc.containsKey("accident")) {
            accidentActive = doc["accident"];
        }
        if (doc.containsKey("lane")) {
            accidentLane = doc["lane"];
        }
        if (doc.containsKey("confidence")) {
            accidentConfidence = doc["confidence"];
        }
        if (doc.containsKey("timestamp")) {
            lastUpdate = doc["timestamp"].as<String>();
        }

        // Alert if new accident
        if (accidentActive && !wasAccident) {
            alertBuzzer();
        }

        // Update lane status based on accident
        if (accidentActive && accidentLane >= 1 && accidentLane <= 3) {
            laneStatus[accidentLane - 1] = 0;  // Block accident lane
        }

        updateDisplay();
        updateLEDs();

        server.send(200, "application/json", "{\"status\":\"ok\"}");
    } else {
        server.send(400, "application/json", "{\"error\":\"No body\"}");
    }
}

void handleLanesUpdate() {
    if (server.hasArg("plain")) {
        String body = server.arg("plain");
        StaticJsonDocument<256> doc;
        DeserializationError error = deserializeJson(doc, body);

        if (error) {
            server.send(400, "application/json", "{\"error\":\"Invalid JSON\"}");
            return;
        }

        // Update lane status
        if (doc.containsKey("lanes")) {
            JsonObject lanes = doc["lanes"];
            for (int i = 1; i <= 3; i++) {
                String key = String(i);
                if (lanes.containsKey(key)) {
                    String status = lanes[key].as<String>();
                    laneStatus[i-1] = (status == "normal") ? 1 : 0;
                }
            }
        }

        if (doc.containsKey("timestamp")) {
            lastUpdate = doc["timestamp"].as<String>();
        }

        // Check if any accidents
        accidentActive = false;
        for (int i = 0; i < 3; i++) {
            if (laneStatus[i] == 0) {
                accidentActive = true;
                accidentLane = i + 1;
                break;
            }
        }

        updateDisplay();
        updateLEDs();

        server.send(200, "application/json", "{\"status\":\"ok\"}");
    } else {
        server.send(400, "application/json", "{\"error\":\"No body\"}");
    }
}

void handleClear() {
    // Clear all alerts
    accidentActive = false;
    accidentLane = 0;
    accidentConfidence = 0;
    for (int i = 0; i < 3; i++) {
        laneStatus[i] = 1;
    }

    updateDisplay();
    updateLEDs();

    server.send(200, "application/json", "{\"status\":\"cleared\"}");
}

// ============== SETUP ==============
void setup() {
    Serial.begin(115200);
    Serial.println("\n\nSAIR Controller Starting...");

    // Initialize I2C for OLED
    Wire.begin();

    // Initialize display
    initDisplay();

    // Initialize LEDs
    initLEDs();

    // Connect to WiFi
    WiFi.begin(ssid, password);
    Serial.print("Connecting to WiFi");

    display.clearDisplay();
    display.setCursor(0, 0);
    display.println("Connecting WiFi...");
    display.display();

    int attempts = 0;
    while (WiFi.status() != WL_CONNECTED && attempts < 30) {
        delay(500);
        Serial.print(".");
        attempts++;
    }

    if (WiFi.status() != WL_CONNECTED) {
        Serial.println("\nWiFi connection failed!");
        display.println("WiFi Failed!");
        display.display();
        return;
    }

    Serial.println();
    Serial.println("WiFi connected!");
    Serial.print("IP Address: ");
    Serial.println(WiFi.localIP());

    // Setup HTTP server routes
    server.on("/", handleRoot);
    server.on("/status", HTTP_GET, handleStatus);
    server.on("/status", HTTP_POST, handleStatusUpdate);
    server.on("/lanes", HTTP_POST, handleLanesUpdate);
    server.on("/clear", HTTP_POST, handleClear);

    // Enable CORS
    server.enableCORS(true);

    server.begin();
    Serial.println("HTTP server started");

    // Show startup screen
    showStartupScreen();

    // Initial display update
    updateDisplay();
    updateLEDs();

    Serial.println("\n========================================");
    Serial.println("SAIR Controller Ready");
    Serial.printf("IP: %s\n", WiFi.localIP().toString().c_str());
    Serial.println("Endpoints:");
    Serial.println("  GET  /        - Web interface");
    Serial.println("  GET  /status  - Get current status");
    Serial.println("  POST /status  - Update accident status");
    Serial.println("  POST /lanes   - Update lane status");
    Serial.println("  POST /clear   - Clear all alerts");
    Serial.println("========================================\n");
}

// ============== LOOP ==============
void loop() {
    server.handleClient();

    // Check WiFi connection
    static unsigned long lastCheck = 0;
    if (millis() - lastCheck > 10000) {  // Every 10 seconds
        lastCheck = millis();
        if (WiFi.status() != WL_CONNECTED) {
            Serial.println("WiFi disconnected, reconnecting...");
            WiFi.reconnect();
        }
    }

    // Blink red LED if accident active
    static unsigned long lastBlink = 0;
    if (accidentActive && millis() - lastBlink > 500) {
        lastBlink = millis();
        digitalWrite(LED_RED_PIN, !digitalRead(LED_RED_PIN));
    }

    delay(10);
}
