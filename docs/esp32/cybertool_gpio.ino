// Protocolo por USB serie a 115200:  SET <pin> <0|1>   GET <pin>
// Ajustá las listas a tu placa. Solo se permiten estos pines.
const int OUTPUTS[] = {2, 16, 17, 18, 19};
const int INPUTS[] = {32, 33, 34, 35};

bool in(int pin, const int *list, int n) {
  for (int i = 0; i < n; i++) if (list[i] == pin) return true;
  return false;
}

void setup() {
  Serial.begin(115200);
  for (int p : OUTPUTS) pinMode(p, OUTPUT);
}

void loop() {
  if (!Serial.available()) return;
  String line = Serial.readStringUntil('\n');
  int pin, value;
  if (sscanf(line.c_str(), "SET %d %d", &pin, &value) == 2 && in(pin, OUTPUTS, 5)) {
    digitalWrite(pin, value ? HIGH : LOW);
    Serial.printf("OK %d %d\n", pin, value ? 1 : 0);
  } else if (sscanf(line.c_str(), "GET %d", &pin) == 1 && in(pin, INPUTS, 4)) {
    Serial.printf("VAL %d %d\n", pin, analogRead(pin));
  } else {
    Serial.println("ERR");
  }
}
