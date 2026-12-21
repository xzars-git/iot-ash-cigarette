/**
 * Your Wi-Fi and broker. Copy this file to config.h (same folder) and fill it in. config.h is in .gitignore:
 * it holds a password, so it never goes to GitHub.
 */
#pragma once

#define WIFI_SSID     "your-wifi-name"
#define WIFI_PASSWORD "your-wifi-password"

// The PC that runs Mosquitto and the server: its address on the Wi-Fi (ipconfig on the PC), NOT localhost.
#define MQTT_HOST     "192.168.1.10"
#define MQTT_PORT     1883
