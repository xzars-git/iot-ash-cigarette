/**
 * Your Wi-Fi. Copy this file to config.h (same folder) and fill it in. config.h is in .gitignore: it holds a password,
 * so it never goes to GitHub.
 */
#pragma once

#define WIFI_SSID     "your-wifi-name"
#define WIFI_PASSWORD "your-wifi-password"

// The PC that runs Mosquitto and the server: its address on this Wi-Fi (ipconfig, the IPv4 address), NOT localhost.
#define MQTT_HOST     "192.168.1.10"
#define MQTT_PORT     1883

// The server's web address, where the gas clips are sent: the same PC, port 8000. The server must listen on the network
// (ASH_HTTP_HOST=0.0.0.0, see README.md). If the server has an API token (ASH_API_TOKEN), put it here; if not, leave "".
#define SERVER_PORT   8000
#define API_TOKEN     ""
