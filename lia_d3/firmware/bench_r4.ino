// Arduino UNO R4 WiFi bench stub for serial light/lamp commands
const int LDR_PIN = A0;
const int LED_PIN = 9;

void setup() {
  Serial.begin(115200);
  pinMode(LED_PIN, OUTPUT);
  analogWrite(LED_PIN, 0);
}

void loop() {
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd == "READ_LIGHT") {
      int raw = analogRead(LDR_PIN);
      float pct = (raw / 1023.0f) * 100.0f;
      Serial.println(pct, 1);
    } else if (cmd.startsWith("SET_LAMP ")) {
      int pct = cmd.substring(9).toInt();
      pct = constrain(pct, 0, 100);
      analogWrite(LED_PIN, map(pct, 0, 100, 0, 255));
    }
  }
}
