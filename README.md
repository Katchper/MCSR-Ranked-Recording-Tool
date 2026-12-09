# MCSR Ranked Recording Tool

A tool for automatically starting and stopping recordings for MCSR Ranked games.

The tool removes the need to manually manage recordings and makes it easier to organise and manage your gameplay footage.


## Features

- 🎥 Automatically starts OBS recording when an MCSR Ranked game begins
- ⏹️ Automatically stops OBS recording when the game ends
- 📁 Automatically organises recorded videos
- 🏷️ Automatically generates video titles
- 💾 Saves your settings between sessions and versions
- 🔧 Supports OBS Studio
  
## Requirements

- Windows
- OBS Studio
- Minecraft
- MCSR Ranked

<br>

## Manual Install Guide (For Building from Source)

If you want to build the `.exe` yourself from the source code, use the following PyInstaller command:

```bash
pyinstaller --onefile --windowed --icon=Icon.ico --add-data "Icon.ico;." Menu.py
```


<br>

# Quick Start Guide

### 1. Download the Executable

Download the latest `.exe` from the **[Releases](https://github.com/Katchper/MCSR-Ranked-Recording-Tool/releases/latest)** page. 

### 2. Open the App

Launch `MCSR Ranked Recording Tool.exe`.

### 3. Configure Settings

Open the **Settings** page and configure General and OBS settings:

- Minecraft Username
- Minecraft Log Directory
    (Requires the folder containing latest.log file for the mcsr ranked instance, example being: `C:\Users\YourUser\AppData\Roaming\PrismLauncher\instances\MCSRRanked\minecraft\logs`)
- Video Sorting
- Video Output Directory
    (default in OBS being `C:/Users/YourUser/Videos`)
- OBS Websocket settings (port, server, password which can be found in obs under tools > websocket server settings)
- Auto Open OBS (Opens when start button is pressed, it will check if already open)
- OBS link directory
    (needs to be mapped to a .lnk program opens start menu by default example being `C:/ProgramData/Microsoft/Windows/Start Menu/Programs/OBS Studio.lnk`)
  
- API Key **CAN BE IGNORED*
### 4. Save Your Settings

Click **Save** to save your configuration. I would highly recommend restarting the recording tool after this step currently.

### 5. Start Recording

Press **Start**.

The tool will monitor your MCSR Ranked game and automatically manage the recording.

## Video Organisation

Recordings can be automatically organised into folders based on the game information.

For example:

```text
Recordings/
├──Completed Runs/
│    ├── 2026-09-22/
│    │   └──  11-38 - Desert Temple.mp4
│    │   └── ...

```

## AUTO STARTING THE APP WITH PRISM LAUNCHER

1. Hit edit on your MCSR Ranked instance in Prism Launcher:

2. Navigate to settings > Custom commands and replace the text with "The path to the\MCSR Ranked Recording Tool.exe"
   

## IF YOU HAVE TOOLSCREEN INSTALLED

If anyone is interested in doing this, the reason for this section is adding it to the toolscreen prelaunch.txt doesnt work (at least it didn't for me). 

### Steps
1. Create a .bat file somewhere on your PC, mine is on my desktop for example
  
2. Edit this .bat file and insert the following:
   
make sure its the correct path to the executable the name of the executable matches E.G. Version number

```bash
@echo off

start "" /B "%INST_JAVA%" -jar "%INST_DIR%\Toolscreen.jar"

start "" "C:\EDIT THIS WITH THE FULL PATH TO THE RECORDING TOOL\MCSR.Ranked.Recording.Tool.V1.1.4.exe" --autostart

exit /b 0
```
3. Save the .bat file

4. Hit edit on your MCSR Ranked instance in Prism Launcher:

5. Navigate to settings > Custom commands and replace the text with "The path to the\.bat"
   
<img width="923" height="497" alt="image" src="https://github.com/user-attachments/assets/00f4c14f-6aa5-4cb2-a976-83635e12c20e" />
