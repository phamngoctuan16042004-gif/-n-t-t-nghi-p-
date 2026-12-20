#include <Arduino.h>
#include <AccelStepper.h>
#include <Servo.h>
#include <math.h>
#include <stdlib.h>

// ============== CNC SHIELD V3 ==============

const byte ENABLE_PIN = 8;

// CAM BIEN VA BANG TAI
const byte CB1_PIN = 12;
const byte CB2_PIN = 13;
const byte RELAY_IN1 = A1;
const byte RELAY_ON = LOW;
const byte RELAY_OFF = HIGH;
const unsigned long CB1_STOP_TIME = 5000UL;

unsigned long cb1StopStarted = 0;
bool cb1Timing = false;
bool cb1Triggered = false;
bool conveyorStopped = false;
unsigned long lastConveyorPrint = 0;

// CB2: ghi nho su kien phat hien PCB, cho du lenh YOLO den truoc hay sau.
bool cb2Triggered = false;
bool cb2EventLatched = false;
bool cb2HoldConveyor = false;
// Chi cho bang tai chay lai sau khi tay gap hoan tat VA CB2 het vat.
bool armCycleComplete = false;
char pendingCommand = 0;

// ============== SERVO KEP GAP PCB ==============
// Tin hieu servo noi vao chan A5 Arduino Uno.
Servo gripperServo;
const byte SERVO_PIN = A5;
const int SERVO_GRAB_ANGLE = 40;     // Dong kep de gap PCB
const int SERVO_RELEASE_ANGLE = 0;   // Mo kep de tha PCB

AccelStepper motorX(AccelStepper::DRIVER, 2, 5);
AccelStepper motorY(AccelStepper::DRIVER, 3, 6);
AccelStepper motorZ(AccelStepper::DRIVER, 4, 7);

const byte HOME_X_PIN = 9;  // Cong tac HOME X tren chan X- cua CNC Shield V3
const byte HOME_Y_PIN = 10;
const byte HOME_Z_PIN = 11;

// Y da test: HIGH ve HOME, LOW di ra
const int HOME_DIR_Y = +1;
const int HOME_DIR_Z = -1;

// Doi dau nay neu X quay sai chieu khi di den vi tri tha
const int X_DROP_DIR = -1;
// Chieu X di tim cong tac HOME. Neu X chay xa cong tac, doi +1 thanh -1.
const int HOME_DIR_X = +1;

// ============== THONG SO DONG CO ==============

const float FULL_STEPS_X = 200.0;
const float FULL_STEPS_Y = 200.0;
const float FULL_STEPS_Z = 200.0;

const float MICROSTEP_X = 16.0;
const float MICROSTEP_Y = 16.0;
const float MICROSTEP_Z = 16.0;

const float RATIO_X = 1.0;
const float RATIO_Y = 1.0;
const float RATIO_Z = 1.0;

const float TARGET_X_DEG = 90.0;
// He so hieu chinh da duoc nguoi dung thu nghiem xac nhan.
const float X_CALIBRATION = 0.60;
const float TARGET_X_SECOND_DEG = 60.0; // Diem tha cho PCB thu hai tro di
const float TARGET_Y_DEG = 40.0;
const float TARGET_Z_DEG = 17.0;

const float HOME_SPEED = 150.0;
const float LATCH_SPEED = 60.0;
const float MOVE_SPEED = 300.0;
const float MOVE_ACCEL = 120.0;

const long CLEARANCE_STEPS = 40;
const long MAX_PHASE_STEPS = 4000;

const unsigned long PHASE_TIMEOUT_MS = 30000UL;
const unsigned long DEBOUNCE_MS = 10UL;
const unsigned long HOME_WAIT_MS = 3000UL;
const unsigned long GRAB_WAIT_MS = 5000UL;
const unsigned long DROP_WAIT_MS = 2000UL;
const unsigned long MOVE_TIMEOUT_MS = 60000UL;

// ============== TRANG THAI HOME ==============

enum HomeState {
  RELEASE_SWITCH,
  CLEAR_SWITCH,
  SEEK_SWITCH,
  LATCH_SWITCH,
  HOME_DONE
};

struct Axis {
  AccelStepper *motor;
  byte homePin;
  int homeDir;
  HomeState state;
  bool refining;
  unsigned long phaseStarted;
  long phaseStartPosition;
  bool rawPressed;
  bool stablePressed;
  unsigned long rawChangedAt;
};

Axis axisY, axisZ;

enum CycleState {
  START_HOME,
  HOME_X,
  WAIT_COMMAND,
  PRE_CYCLE_HOME,
  WAIT_HOME,
  MOVE_GRAB_OUT,
  WAIT_GRAB,
  RETURN_GRAB_HOME,
  MOVE_X_DROP,
  MOVE_OUT,
  WAIT_DROP,
  RETURN_HOME,
  RETURN_X,
  CYCLE_ERROR
};

CycleState cycleState = START_HOME;

bool fault = false;
float targetDropDeg = TARGET_X_DEG;

unsigned long homeReadyAt = 0;
unsigned long grabWaitStarted = 0;
unsigned long dropWaitStarted = 0;
unsigned long moveStarted = 0;
long xTravelSteps = 0; // So buoc X di den vi tri tha

// ============== DOC CONG TAC ==============

bool switchPressed(byte pin) {
  return digitalRead(pin) == LOW;
}

void updateSwitch(Axis &a) {
  bool reading = switchPressed(a.homePin);
  unsigned long now = millis();

  if (reading != a.rawPressed) {
    a.rawPressed = reading;
    a.rawChangedAt = now;
  }

  if (now - a.rawChangedAt >= DEBOUNCE_MS) {
    a.stablePressed = a.rawPressed;
  }
}

// ============== BAO LOI ==============

void fail(const __FlashStringHelper *message) {
  if (fault) return;

  fault = true;
  cycleState = CYCLE_ERROR;

  Serial.println(message);
  Serial.println(F("DUNG CHUONG TRINH. Kiem tra cong tac va co khi."));
}

// ============== TIM HOME Y/Z ==============

void enterState(Axis &a, HomeState next) {
  a.state = next;
  a.phaseStarted = millis();
a.phaseStartPosition = a.motor->currentPosition();

  if (next == RELEASE_SWITCH || next == CLEAR_SWITCH) {
    a.motor->setSpeed(-a.homeDir * HOME_SPEED);
  } else if (next == SEEK_SWITCH) {
    a.motor->setSpeed(a.homeDir * HOME_SPEED);
  } else if (next == LATCH_SWITCH) {
    a.motor->setSpeed(a.homeDir * LATCH_SPEED);
  }
}

void beginHoming(Axis &a) {
  a.refining = false;
  updateSwitch(a);

  if (a.stablePressed) {
    enterState(a, RELEASE_SWITCH);
  } else {
    enterState(a, SEEK_SWITCH);
  }
}

void initAxis(Axis &a, AccelStepper &motor,
              byte pin, int direction) {
  a.motor = &motor;
  a.homePin = pin;
  a.homeDir = direction;
  a.refining = false;

  pinMode(pin, INPUT_PULLUP);

  a.rawPressed = switchPressed(pin);
  a.stablePressed = a.rawPressed;
  a.rawChangedAt = millis();

  motor.setMaxSpeed(MOVE_SPEED);
  motor.setAcceleration(MOVE_ACCEL);
  motor.setMinPulseWidth(5);

  beginHoming(a);
}

void updateHoming(Axis &a) {
  if (fault || a.state == HOME_DONE) return;

  updateSwitch(a);

  long traveled = labs(
    a.motor->currentPosition() - a.phaseStartPosition
  );

  if (millis() - a.phaseStarted > PHASE_TIMEOUT_MS ||
      traveled > MAX_PHASE_STEPS) {
    fail(F("LOI HOME: qua gioi han hanh trinh/thoi gian."));
    return;
  }

  switch (a.state) {
    case RELEASE_SWITCH:
      if (!a.rawPressed && !a.stablePressed) {
        enterState(a, CLEAR_SWITCH);
      } else {
        a.motor->runSpeed();
      }
      break;

    case CLEAR_SWITCH:
      if (traveled >= CLEARANCE_STEPS) {
        if (a.refining) {
          enterState(a, LATCH_SWITCH);
        } else {
          enterState(a, SEEK_SWITCH);
        }
      } else {
        a.motor->runSpeed();
      }
      break;

    case SEEK_SWITCH:
    case LATCH_SWITCH:
      if (a.rawPressed) {
        if (a.stablePressed) {
          if (a.state == SEEK_SWITCH) {
            a.refining = true;
            enterState(a, RELEASE_SWITCH);
          } else {
            a.motor->setCurrentPosition(0);
            a.motor->moveTo(0);
            a.state = HOME_DONE;

            if (a.homePin == HOME_Y_PIN) {
              Serial.println(F("Y HOME OK"));
            } else {
              Serial.println(F("Z HOME OK"));
            }
          }
        }
      } else {
        a.motor->runSpeed();
      }
      break;

    case HOME_DONE:
      break;
  }
}

void updateConveyor();

// ============== TIM HOME VAT LY TRUC X ==============
// Cong tac X noi giua D9 va GND (INPUT_PULLUP, nhan = LOW).
// Ham nay chi chay khi Y/Z da dung, nen co the homing X theo cach blocking.
bool homeXBlocking() {
  const unsigned long X_HOME_TIMEOUT_MS = 20000UL;
  const long X_HOME_MAX_STEPS = 6000;
  unsigned long started = millis();
  long startPos = motorX.currentPosition();

  pinMode(HOME_X_PIN, INPUT_PULLUP);
  motorX.setMaxSpeed(HOME_SPEED);
  motorX.setAcceleration(MOVE_ACCEL);

  // Neu cong tac dang bi nhan, lui ra den khi nha cong tac.
  if (digitalRead(HOME_X_PIN) == LOW) {
    motorX.setSpeed(-HOME_DIR_X * HOME_SPEED);
    while (digitalRead(HOME_X_PIN) == LOW) {
      updateConveyor();
      motorX.runSpeed();
      if (millis() - started > X_HOME_TIMEOUT_MS ||
          labs(motorX.currentPosition() - startPos) > X_HOME_MAX_STEPS) {
        fail(F("LOI HOME X: khong nha duoc cong tac. Kiem tra chieu HOME_X."));
        return false;
      }
    }
    // Lui them mot doan nho de tach khoi cong tac.
    motorX.move(-HOME_DIR_X * CLEARANCE_STEPS);
    while (motorX.distanceToGo() != 0) {
      updateConveyor();
      motorX.run();
      if (millis() - started > X_HOME_TIMEOUT_MS) {
        fail(F("LOI HOME X: qua thoi gian lui cong tac."));
        return false;
      }
    }
  }

  // Tim cong tac theo chieu HOME.
  started = millis();
  startPos = motorX.currentPosition();
  motorX.setSpeed(HOME_DIR_X * HOME_SPEED);
  while (digitalRead(HOME_X_PIN) != LOW) {
    updateConveyor();
    motorX.runSpeed();
    if (millis() - started > X_HOME_TIMEOUT_MS ||
        labs(motorX.currentPosition() - startPos) > X_HOME_MAX_STEPS) {
      fail(F("LOI HOME X: khong tim thay cong tac. Kiem tra D9 va HOME_DIR_X."));
      return false;
    }
  }

  // Cho cong tac on dinh, xac nhan lai.
  delay(DEBOUNCE_MS);
  if (digitalRead(HOME_X_PIN) != LOW) {
    fail(F("LOI HOME X: cong tac khong on dinh."));
    return false;
  }

  motorX.setCurrentPosition(0);
  motorX.moveTo(0);
  Serial.println(F("X HOME OK - da xac lap toa do 0 vat ly."));
  return true;
}

// ============== DOI GOC SANG XUNG ==============

long angleToSteps(float angle, float fullSteps,
                  float microstep, float ratio) {
  return lround(
    angle * fullSteps * microstep * ratio / 360.0
  );
}

// ============== PYTHON YOLO SERIAL ==============

// ============== PYTHON YOLO SERIAL ==============
// Gui A = PCB dat (X 90 do), B = PCB loi (X 60 do).
// Gui STATUS de xem trang thai; STOP de dung chu trinh.

void showStatus() {
  Serial.println();
  Serial.println(F("========== ROBOT STATUS =========="));
  Serial.print(F("CYCLE STATE: "));
  switch (cycleState) {
    case START_HOME: Serial.println(F("START_HOME")); break;
    case HOME_X: Serial.println(F("HOME_X")); break;
    case WAIT_COMMAND: Serial.println(F("WAIT_COMMAND")); break;
    case PRE_CYCLE_HOME: Serial.println(F("PRE_CYCLE_HOME")); break;
    case WAIT_HOME: Serial.println(F("WAIT_HOME")); break;
    case MOVE_GRAB_OUT: Serial.println(F("MOVE_GRAB_OUT")); break;
    case WAIT_GRAB: Serial.println(F("WAIT_GRAB")); break;
    case RETURN_GRAB_HOME: Serial.println(F("RETURN_GRAB_HOME")); break;
    case MOVE_X_DROP: Serial.println(F("MOVE_X_DROP")); break;
    case MOVE_OUT: Serial.println(F("MOVE_OUT")); break;
    case WAIT_DROP: Serial.println(F("WAIT_DROP")); break;
    case RETURN_HOME: Serial.println(F("RETURN_HOME")); break;
    case RETURN_X: Serial.println(F("RETURN_X")); break;
    case CYCLE_ERROR: Serial.println(F("CYCLE_ERROR")); break;
  }
  Serial.print(F("Y HOME: ")); Serial.println(axisY.state == HOME_DONE ? F("OK") : F("NOT HOME"));
  Serial.print(F("Z HOME: ")); Serial.println(axisZ.state == HOME_DONE ? F("OK") : F("NOT HOME"));
  Serial.print(F("X POSITION STEPS: ")); Serial.println(motorX.currentPosition());
  Serial.print(F("SELECTED X DROP: ")); Serial.println(targetDropDeg, 1);
  Serial.print(F("FAULT: ")); Serial.println(fault ? F("YES") : F("NO"));
  Serial.println(F("=================================="));
}

void startCycle() {
  if (fault || cycleState != WAIT_COMMAND) return;

  // Moi chu ky deu tim HOME lai ca 3 truc X/Y/Z truoc khi gap.
  grabWaitStarted = 0;
  dropWaitStarted = 0;
  homeReadyAt = 0;

  beginHoming(axisY);
  beginHoming(axisZ);

  moveStarted = millis();
  cycleState = PRE_CYCLE_HOME;

  Serial.println(F("NHAN LENH 1/2: BAT DAU TIM HOME Y/Z."));
  Serial.println(F("Y/Z HOME OK SE TIM HOME X."));
}

// ============== SERIAL TU PYTHON YOLO ==============
// Python gui '1' = PCB loai 1 (chi co class G).
// Python gui '2' = PCB loai 2 (co C/D/T hoac nhieu class).
// Khong con su dung Hercules.

void processSerialCommand(char c) {
  if (c == '\r' || c == '\n' || c == ' ') return;

  if (c == '1' || c == '2') {
    if (fault) {
      Serial.println(F("SYSTEM ERROR - KIEM TRA CO KHI ROI RESET ARDUINO"));
      return;
    }
    if (cycleState != WAIT_COMMAND) {
      Serial.println(F("BUSY - ROBOT DANG CHAY, BO QUA PCB MOI"));
      return;
    }

    if (pendingCommand != 0) {
      Serial.println(F("DANG CHO CB2 - BO QUA LENH PCB MOI"));
      return;
    }

    // Chi ghi nho ket qua YOLO. CHUA cho canh tay gap o day.
    pendingCommand = c;
    Serial.print(c == '1' ? F("DA NHAN PCB LOAI 1")
                          : F("DA NHAN PCB LOAI 2"));
    Serial.println(F(" - DANG CHO CAM BIEN CB2."));
    return;
  }

  if (c == '!') {
    motorX.stop();
    motorY.stop();
    motorZ.stop();
    motorX.setCurrentPosition(motorX.currentPosition());
    motorY.setCurrentPosition(motorY.currentPosition());
    motorZ.setCurrentPosition(motorZ.currentPosition());
    fault = true;
    cycleState = CYCLE_ERROR;
    Serial.println(F("STOP RECEIVED - MOTION HALTED; CHECK ARM BEFORE RESET"));
  }
}

// Chi bat dau chu trinh gap khi da co ca lenh YOLO va su kien CB2.
void tryStartPendingCycle() {
  if (fault || cycleState != WAIT_COMMAND) return;
  if (pendingCommand == 0 || !cb2EventLatched) return;

  char command = pendingCommand;
  pendingCommand = 0;
  cb2EventLatched = false;

  // Giu bang tai dung trong suot chu trinh gap/tha.
  cb2HoldConveyor = true;
  armCycleComplete = false;

  targetDropDeg = (command == '1')
                    ? TARGET_X_DEG
                    : TARGET_X_SECOND_DEG;

  Serial.print(F("CB2 DA PHAT HIEN PCB - BAT DAU GAP. X DROP "));
  Serial.print(targetDropDeg, 1);
  Serial.println(F(" DEG"));

  startCycle();
}

void readSerialCommand() {
  static char buffer[12];
  static byte index = 0;

  while (Serial.available() > 0) {
    char c = Serial.read();

    // Lenh phan loai 1/2 duoc gui kem ky tu xuong dong tu Python.
    if (c == '1' || c == '2') {
      index = 0;
      buffer[0] = '\0';
      processSerialCommand(c);
      continue;
    }

    if (c == '!' ) {
      index = 0;
      buffer[0] = '\0';
      processSerialCommand('!');
      continue;
    }

    if (c == '\r' || c == '\n') {
      buffer[index] = '\0';
      if (strcmp(buffer, "STATUS") == 0) {
        showStatus();
      } else if (strcmp(buffer, "STOP") == 0) {
        processSerialCommand('!');
      } else if (index > 0) {
        Serial.println(F("UNKNOWN COMMAND. USE 1/2/STATUS/STOP"));
      }
      index = 0;
      buffer[0] = '\0';
      continue;
    }

    if (index < sizeof(buffer) - 1) {
      if (c >= 'a' && c <= 'z') c -= 32;
      buffer[index++] = c;
      buffer[index] = '\0';

      if (strcmp(buffer, "STATUS") == 0) {
        showStatus();
        index = 0;
        buffer[0] = '\0';
      } else if (strcmp(buffer, "STOP") == 0) {
        processSerialCommand('!');
        index = 0;
        buffer[0] = '\0';
      }
    } else {
      index = 0;
      buffer[0] = '\0';
      Serial.println(F("COMMAND TOO LONG"));
    }
  }
}

// DIEU KHIEN BANG TAI: CB1 dung 5 giay, CB2 dung den khi het vat.
void updateConveyor() {
  const unsigned long now = millis();
  const bool cb1Detected = (digitalRead(CB1_PIN) == LOW);
  const bool cb2Detected = (digitalRead(CB2_PIN) == LOW);

  // Bat canh su kien CB2 theo canh xuong: chi ghi nhan mot lan moi PCB.
  if (cb2Detected && !cb2Triggered) {
    cb2Triggered = true;
    cb2EventLatched = true;
    cb2HoldConveyor = true;
    Serial.println(F("CB2 PHAT HIEN PCB - DA GHI NHO SU KIEN."));
  }

  if (!cb2Detected) {
    cb2Triggered = false;
  }

  // Tay gap da xong nhung neu PCB van con o CB2 thi tiep tuc dung.
  // Chi nha khoa bang tai khi ca hai dieu kien deu dung.
  if (armCycleComplete && !cb2Detected) {
    armCycleComplete = false;
    cb2HoldConveyor = false;
    cb2EventLatched = false;
    pendingCommand = 0;

    Serial.println(F("TAY GAP HOAN TAT"));
    Serial.println(F("CB2 KHONG CON VAT"));
    Serial.println(F("BANG TAI CHAY LAI"));

    // Bao cho Python biet Arduino da san sang nhan PCB tiep theo.
    Serial.println(F("READY_FOR_PCB"));
  }

  if (cb1Detected && !cb1Triggered) {
    cb1Triggered = true;
    cb1Timing = true;
    cb1StopStarted = now;
    Serial.println(F("CB1 PHAT HIEN VAT - DUNG BANG TAI 5 GIAY"));
  }

  if (!cb1Detected) cb1Triggered = false;

  if (cb1Timing && now - cb1StopStarted >= CB1_STOP_TIME) {
    cb1Timing = false;
    Serial.println(F("CB1 HET 5 GIAY"));
  }

  const bool mustStop = cb1Timing || cb2Detected || cb2HoldConveyor;

  if (mustStop) {
    digitalWrite(RELAY_IN1, RELAY_OFF);
    if (!conveyorStopped) {
      conveyorStopped = true;
      Serial.println(F("BANG TAI DUNG"));
    }
  } else {
    digitalWrite(RELAY_IN1, RELAY_ON);
    if (conveyorStopped) {
      conveyorStopped = false;
      Serial.println(F("BANG TAI CHAY"));
    }
  }

  if (now - lastConveyorPrint >= 500UL) {
    lastConveyorPrint = now;
    Serial.print(F("CB1: "));
    Serial.print(cb1Detected ? F("CO VAT") : F("KHONG VAT"));
    Serial.print(F(" | CB2: "));
    Serial.print(cb2Detected ? F("CO VAT") : F("KHONG VAT"));
    Serial.print(F(" | BANG TAI: "));
    Serial.print(mustStop ? F("DUNG") : F("CHAY"));
    Serial.print(F(" | YOLO DA LUU: "));
    Serial.print(pendingCommand == '1' ? F("LOAI 1") :
                 pendingCommand == '2' ? F("LOAI 2") : F("CHUA CO"));
    Serial.print(F(" | TAY GAP: "));
    Serial.println(armCycleComplete ? F("DA HOAN TAT") : F("CHUA HOAN TAT"));
  }
}

// ============== SETUP ==============

void setup() {
  Serial.begin(9600);

  pinMode(HOME_X_PIN, INPUT_PULLUP);
  pinMode(CB1_PIN, INPUT_PULLUP);
  pinMode(CB2_PIN, INPUT_PULLUP);
  // De updateConveyor ghi nhan CB2 ngay ca khi PCB da nam o CB2 luc khoi dong.
  cb2Triggered = false;
  pinMode(RELAY_IN1, OUTPUT);
  digitalWrite(RELAY_IN1, RELAY_ON);
  conveyorStopped = false;

  pinMode(ENABLE_PIN, OUTPUT);
  digitalWrite(ENABLE_PIN, HIGH);

  // Khoi tao servo: mo kep tai 0 do khi bat dau.
  gripperServo.attach(SERVO_PIN);
  gripperServo.write(SERVO_RELEASE_ANGLE);
  delay(500);
  Serial.println(F("SERVO READY - KEP DANG MO 0 DO"));

  motorX.setMaxSpeed(MOVE_SPEED);
  motorX.setAcceleration(MOVE_ACCEL);
  motorX.setMinPulseWidth(5);

  // Gia tri nay chi la tam thoi; toa do 0 chinh xac duoc dat khi cham cong tac HOME X.
  motorX.setCurrentPosition(0);

  initAxis(axisY, motorY, HOME_Y_PIN, HOME_DIR_Y);
  initAxis(axisZ, motorZ, HOME_Z_PIN, HOME_DIR_Z);

  digitalWrite(ENABLE_PIN, LOW);
  delay(10);

  Serial.println(F("Y/Z BAT DAU TIM HOME. SAU DO X TIM HOME D9."));
  Serial.println(F("PYTHON YOLO: GUI 1=PCB LOAI 1, GUI 2=PCB LOAI 2."));
  Serial.println(F("GUI STATUS DE XEM TRANG THAI; GUI STOP DE DUNG."));
}

// ============== LOOP ==============

void loop() {
  updateConveyor();
  readSerialCommand();
  tryStartPendingCycle();
  if (fault) return;

  switch (cycleState) {

    // Y va Z cung tim HOME khi bat dau
    case START_HOME:
      updateHoming(axisY);
      if (fault) return;

      updateHoming(axisZ);
      if (fault) return;

      if (axisY.state == HOME_DONE &&
          axisZ.state == HOME_DONE) {
        // Them buoc X ve vi tri HOME (toa do 0) sau khi Y/Z HOME xong
        motorX.moveTo(0);
        moveStarted = millis();
        cycleState = HOME_X;
        Serial.println(F("Y/Z HOME OK. X bat dau ve HOME."));
      }
      break;

    // X tim HOME bang cong tac D9 truoc khi Y/Z di ra gap vat
    case HOME_X:
      if (homeXBlocking()) {
        cycleState = WAIT_COMMAND;
        Serial.println(F("ALL HOME OK - CHO PYTHON YOLO GUI 1 HOAC 2."));
        Serial.println(F("READY_FOR_PCB"));
      }
      if (fault) return;
      break;

    // Dung tai HOME, cho Python YOLO gui 1/2
    case WAIT_COMMAND:
      break;

    // Moi chu ky: homing lai Y/Z, sau do homing X bang cong tac D9.
    // Chi khi ca 3 truc HOME thanh cong moi bat dau dem 3 giay.
    case PRE_CYCLE_HOME:
      if (millis() - moveStarted > MOVE_TIMEOUT_MS) {
        fail(F("LOI: qua thoi gian HOME truoc chu ky."));
        return;
      }

      updateHoming(axisY);
      if (fault) return;

      updateHoming(axisZ);
      if (fault) return;

      if (axisY.state == HOME_DONE &&
          axisZ.state == HOME_DONE) {

        Serial.println(F("Y/Z HOME OK. X BAT DAU TIM HOME D9."));

        if (homeXBlocking()) {
          if (fault) return;

          homeReadyAt = millis();
          moveStarted = millis();
          cycleState = WAIT_HOME;

          Serial.println(F("ALL 3 TRUC X/Y/Z HOME OK."));
          Serial.println(F("CHO 3 GIAY ROI BAT DAU GAP PCB."));
        }
      }
      break;

    // Sau khi ca 3 truc HOME, cho 3 giay roi Y/Z di ra gap vat
    case WAIT_HOME:
      if (millis() - homeReadyAt >= HOME_WAIT_MS) {
        long stepsY = angleToSteps(
          TARGET_Y_DEG, FULL_STEPS_Y, MICROSTEP_Y, RATIO_Y
        );
        long stepsZ = angleToSteps(
          TARGET_Z_DEG, FULL_STEPS_Z, MICROSTEP_Z, RATIO_Z
        );

        motorY.moveTo(-HOME_DIR_Y * stepsY);
        motorZ.moveTo(-HOME_DIR_Z * stepsZ);
        moveStarted = millis();
        cycleState = MOVE_GRAB_OUT;
        Serial.println(F("Y/Z di ra gap vat truoc khi X quay 90 do."));
      }
      break;

    // Y/Z di ra vi tri gap vat
    case MOVE_GRAB_OUT:
      if (millis() - moveStarted > MOVE_TIMEOUT_MS) {
        fail(F("LOI: qua thoi gian Y/Z di ra gap vat."));
        return;
      }
      motorY.run();
      motorZ.run();
      if (motorY.distanceToGo() == 0 && motorZ.distanceToGo() == 0) {
        // Y/Z da den vi tri gap: dong kep servo 40 do.
        gripperServo.write(SERVO_GRAB_ANGLE);
        Serial.println(F("SERVO DONG KEP - 40 DO: DA GAP PCB"));

        grabWaitStarted = millis();
        cycleState = WAIT_GRAB;
        Serial.println(F("Y/Z da den vi tri gap. Cho 5 giay."));
      }
      break;

    // Giu vat 5 giay
    case WAIT_GRAB:
      if (millis() - grabWaitStarted >= GRAB_WAIT_MS) {
        beginHoming(axisY);
        beginHoming(axisZ);
        moveStarted = millis();
        cycleState = RETURN_GRAB_HOME;
        Serial.println(F("Gap xong. Y/Z thu ve HOME truoc khi X quay."));
      }
      break;

    // Thu Y/Z ve HOME sau khi gap vat
    case RETURN_GRAB_HOME:
      if (millis() - moveStarted > MOVE_TIMEOUT_MS) {
        fail(F("LOI: qua thoi gian Y/Z thu ve sau khi gap."));
        return;
      }
      updateHoming(axisY);
      if (fault) return;
      updateHoming(axisZ);
      if (fault) return;
      if (axisY.state == HOME_DONE && axisZ.state == HOME_DONE) {
        xTravelSteps = lround(
          angleToSteps(targetDropDeg, FULL_STEPS_X,
                       MICROSTEP_X, RATIO_X) * X_CALIBRATION
        );
        // PCB le thu nhat tha o 90 do; PCB ke tiep tha o 60 do.
        motorX.moveTo(X_DROP_DIR * xTravelSteps);
        moveStarted = millis();
        cycleState = MOVE_X_DROP;
        Serial.print(F("Y/Z da ve HOME. X di den diem tha "));
        Serial.print(targetDropDeg, 1);
        Serial.println(F(" do."));
      }
      break;

    // X den vi tri tha truoc khi Y/Z di ra tha vat
    case MOVE_X_DROP:
      if (millis() - moveStarted > MOVE_TIMEOUT_MS) {
        fail(F("LOI: X qua thoi gian den vi tri tha."));
        return;
      }

      motorX.run();

      if (motorX.distanceToGo() == 0) {
        long stepsY = angleToSteps(
          TARGET_Y_DEG, FULL_STEPS_Y, MICROSTEP_Y, RATIO_Y
        );

        long stepsZ = angleToSteps(
          TARGET_Z_DEG, FULL_STEPS_Z, MICROSTEP_Z, RATIO_Z
        );

        motorY.moveTo(-HOME_DIR_Y * stepsY);
        motorZ.moveTo(-HOME_DIR_Z * stepsZ);

        moveStarted = millis();
        cycleState = MOVE_OUT;
        Serial.println(F("X den diem tha. Y ra 60 do, Z ra 20 do."));
      }
      break;

    // Y/Z di ra vi tri tha
    case MOVE_OUT:
      if (millis() - moveStarted > MOVE_TIMEOUT_MS) {
        fail(F("LOI: qua thoi gian Y/Z di ra."));
        return;
      }

      motorY.run();
      motorZ.run();

      if (motorY.distanceToGo() == 0 &&
          motorZ.distanceToGo() == 0) {
        // Y/Z da den vi tri tha: mo kep servo ve 0 do.
        gripperServo.write(SERVO_RELEASE_ANGLE);
        Serial.println(F("SERVO MO KEP - 0 DO: DA THA PCB"));

        dropWaitStarted = millis();
        cycleState = WAIT_DROP;
        Serial.println(F("Y/Z den vi tri tha. Cho 2 giay."));
      }
      break;

    // Tha vat xong, thu Y/Z ve HOME truoc
    case WAIT_DROP:
      if (millis() - dropWaitStarted >= DROP_WAIT_MS) {
        beginHoming(axisY);
        beginHoming(axisZ);

        moveStarted = millis();
        cycleState = RETURN_HOME;
        Serial.println(F("Tha xong. Y/Z bat dau thu ve HOME."));
      }
      break;

    // Y va Z cung ve HOME
    case RETURN_HOME:
      if (millis() - moveStarted > MOVE_TIMEOUT_MS) {
        fail(F("LOI: qua thoi gian Y/Z ve HOME."));
        return;
      }

      updateHoming(axisY);
      if (fault) return;

      updateHoming(axisZ);
      if (fault) return;

      if (axisY.state == HOME_DONE &&
          axisZ.state == HOME_DONE) {
        // Lenh quay ve theo so buoc TUONG DOI va dao dau so buoc.
        // X_DROP_DIR = -1 thi di ra la am, quay ve la duong.
        motorX.move(-X_DROP_DIR * xTravelSteps);

        moveStarted = millis();
        cycleState = RETURN_X;
        Serial.println(F("Y/Z HOME OK. X quay nguoc ve vi tri ban dau."));
      }
      break;

    // X quay nguoc ve vi tri ban dau
    case RETURN_X:
      if (millis() - moveStarted > MOVE_TIMEOUT_MS) {
        fail(F("LOI: X qua thoi gian quay ve."));
        return;
      }

      motorX.run();

      if (motorX.distanceToGo() == 0) {
        Serial.println(F("X da quay nguoc ve vi tri ban dau."));
        cycleState = WAIT_COMMAND;
        // Khong nha bang tai tai day. Cho updateConveyor xac nhan CB2 da het vat.
        armCycleComplete = true;
        cb2HoldConveyor = true;
        Serial.println(F("CHU KY TAY GAP HOAN TAT - DANG CHO CB2 KHONG CON VAT."));
        Serial.println(F("BANG TAI VAN DUNG CHO DEN KHI PCB ROI CB2."));
      }
      break;

    case CYCLE_ERROR:
      break;
  }
}