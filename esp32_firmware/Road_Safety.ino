
#include <Arduino.h>
#include <math.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>

// ==========================================
// ROAD ACCIDENT PREVENTION SYSTEM
// ESP32 DEVKIT V1
// ==========================================

#define TRIG1 5
#define ECHO1 18

#define TRIG2 19
#define ECHO2 21

#define LDR_PIN 34

#define SDA_PIN 23
#define SCL_PIN 22

#define BUZZER_PIN 25

#define LCD_ADDRESS 0x27

LiquidCrystal_I2C lcd(LCD_ADDRESS, 16, 2);

// ==========================================
// CONFIGURATION
// ==========================================

const float CRITICAL_DISTANCE = 30.0;
const float WARNING_DISTANCE = 100.0;

// LDR divider orientation and threshold depend on the physical circuit.
// Set by calibration/bench test; 1200 is a safe starting value for 0-4095 ADC.
const int DARK_ADC_THRESHOLD = 1200;

// Number of samples used for lighting classification
const int LIGHT_SAMPLES = 20;

// Threshold percentages
const int MODERATE_THRESHOLD = 30;
const int DARK_THRESHOLD = 70;

enum LightCondition {
  BRIGHT,
  MODERATE,
  DARK
};

LightCondition lightCondition = BRIGHT;

float distance1 = -1;
float distance2 = -1;

int darkPercentage = 0;
int riskScore = 0;

String riskLevel = "LOW";
String hazardMessage = "ROAD CLEAR";

unsigned long lastSensorRead = 0;
unsigned long lastLCDUpdate = 0;

bool buzzerState = false;

// ==========================================
// ULTRASONIC SENSOR
// ==========================================

float readDistance(int trigPin, int echoPin) {

  digitalWrite(trigPin, LOW);
  delayMicroseconds(3);

  digitalWrite(trigPin, HIGH);
  delayMicroseconds(10);

  digitalWrite(trigPin, LOW);

  unsigned long duration = pulseIn(echoPin, HIGH, 25000);

  if (duration == 0) return -1;

  float distance = duration * 0.0343 / 2.0;

  if (!isfinite(distance) || distance < 2 || distance > 400) return -1;

  return distance;
}

// ==========================================
// LDR LIGHT CLASSIFICATION
// ==========================================

void readLightCondition() {

  int darkCount = 0;

  for (int i = 0; i < LIGHT_SAMPLES; i++) {

    // GPIO34 is ADC-only. This threshold assumes darker conditions reduce
    // ADC reading. Reverse/adjust after testing the physical divider.
    if (analogRead(LDR_PIN) < DARK_ADC_THRESHOLD) {
      darkCount++;
    }

    delay(5);
  }

  darkPercentage =
    (darkCount * 100) / LIGHT_SAMPLES;

  if (darkPercentage >= DARK_THRESHOLD) {

    lightCondition = DARK;

  }

  else if (darkPercentage >= MODERATE_THRESHOLD) {

    lightCondition = MODERATE;

  }

  else {

    lightCondition = BRIGHT;
  }
}

// ==========================================
// SENSOR READING
// ==========================================

void readSensors() {

  distance1 = readDistance(TRIG1, ECHO1);

  delay(40);

  distance2 = readDistance(TRIG2, ECHO2);

  readLightCondition();
}

// ==========================================
// RISK CALCULATION
// ==========================================

void calculateRisk() {

  riskScore = 0;

  bool criticalObstacle = false;
  bool obstacleDetected = false;

  // Front sensor
  if (distance1 > 0) {

    if (distance1 <= CRITICAL_DISTANCE) {
      riskScore += 50;
      criticalObstacle = true;
      obstacleDetected = true;
    }

    else if (distance1 <= WARNING_DISTANCE) {
      riskScore += 25;
      obstacleDetected = true;
    }
  }

  // Second sensor
  if (distance2 > 0) {

    if (distance2 <= CRITICAL_DISTANCE) {
      riskScore += 50;
      criticalObstacle = true;
      obstacleDetected = true;
    }

    else if (distance2 <= WARNING_DISTANCE) {
      riskScore += 25;
      obstacleDetected = true;
    }
  }

  // Lighting contribution
  if (lightCondition == MODERATE) {
    riskScore += 10;
  }

  else if (lightCondition == DARK) {
    riskScore += 20;
  }

  riskScore = constrain(riskScore, 0, 100);

  // Risk classification
  if (criticalObstacle || riskScore >= 50) {
    riskLevel = "HIGH";
  }

  else if (riskScore >= 20) {
    riskLevel = "MEDIUM";
  }

  else {
    riskLevel = "LOW";
  }

  // Hazard message
  if (criticalObstacle) {
    hazardMessage = "CLOSE OBSTACLE";
  }

  else if (obstacleDetected) {
    hazardMessage = "OBSTACLE AHEAD";
  }

  else if (lightCondition == DARK) {
    hazardMessage = "LOW LIGHT";
  }

  else if (lightCondition == MODERATE) {
    hazardMessage = "DIM LIGHT";
  }

  else {
    hazardMessage = "ROAD CLEAR";
  }
}

// ==========================================
// BUZZER CONTROL
// ==========================================

void updateBuzzer() {

  unsigned long now = millis();

  if (riskLevel == "HIGH") {

    digitalWrite(BUZZER_PIN, HIGH);

  }

  else if (riskLevel == "MEDIUM") {

    buzzerState = ((now / 300) % 2 == 0);

    digitalWrite(
      BUZZER_PIN,
      buzzerState ? HIGH : LOW
    );

  }

  else {

    digitalWrite(BUZZER_PIN, LOW);

  }
}

// ==========================================
// LCD DISPLAY
// ==========================================

void updateLCD() {

  lcd.clear();

  lcd.setCursor(0, 0);
  lcd.print("RISK:");
  lcd.print(riskLevel);

  lcd.setCursor(0, 1);

  if (lightCondition == DARK) {
    lcd.print("LIGHT: DARK");
  }

  else if (lightCondition == MODERATE) {
    lcd.print("LIGHT: MODERATE");
  }

  else {
    lcd.print("LIGHT: BRIGHT");
  }
}

// ==========================================
// SERIAL MONITOR
// ==========================================

void printSensorData() {

  int ldrRaw = analogRead(LDR_PIN);
  Serial.print("@NEXUS ");
  Serial.print("{\"device_id\":\"ROAD-SAFETY-ESP32\",");
  Serial.print("\"firmware_version\":\"ROAD-SAFETY-1\",");
  Serial.print("\"distance1_cm\":");
  Serial.print(distance1, 1);
  Serial.print(",\"distance2_cm\":");
  Serial.print(distance2, 1);
  Serial.print(",\"ldr_raw\":");
  Serial.print(ldrRaw);
  Serial.print(",\"dark_percent\":");
  Serial.print(darkPercentage);
  Serial.print(",\"risk_score\":");
  Serial.print(riskScore);
  Serial.print(",\"risk_level\":\"");
  Serial.print(riskLevel);
  Serial.print("\",\"hazard\":\"");
  Serial.print(hazardMessage);
  Serial.println("\"}");
}

// ==========================================
// SETUP
// ==========================================

void setup() {

  Serial.begin(115200);

  pinMode(TRIG1, OUTPUT);
  pinMode(ECHO1, INPUT);

  pinMode(TRIG2, OUTPUT);
  pinMode(ECHO2, INPUT);

  pinMode(LDR_PIN, INPUT);

  pinMode(BUZZER_PIN, OUTPUT);

  digitalWrite(TRIG1, LOW);
  digitalWrite(TRIG2, LOW);
  digitalWrite(BUZZER_PIN, LOW);

  // Buzzer: do not power a 5 V active buzzer directly from GPIO25.
  // Use a suitable transistor/MOSFET stage with flyback/current protection.
  Wire.begin(SDA_PIN, SCL_PIN);

  // HC-SR04 Echo outputs are 5 V on common modules. Each Echo must be
  // reduced to <=3.3 V with a voltage divider or level shifter before use.
  lcd.init();
  lcd.backlight();

  lcd.setCursor(0, 0);
  lcd.print("ROAD SAFETY");
  lcd.setCursor(0, 1);
  lcd.print("INITIALIZING");

  delay(2000);

  lcd.clear();

  Serial.println("ROAD ACCIDENT PREVENTION SYSTEM");
  Serial.println("ALL SENSORS INITIALIZED");
}

// ==========================================
// MAIN LOOP
// ==========================================

void loop() {

  unsigned long now = millis();

  if (now - lastSensorRead >= 500) {

    lastSensorRead = now;

    readSensors();

    calculateRisk();

    printSensorData();
  }

  updateBuzzer();

  if (now - lastLCDUpdate >= 500) {

    lastLCDUpdate = now;

    updateLCD();
  }
}
