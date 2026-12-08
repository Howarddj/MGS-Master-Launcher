# MGS Master Launcher

An all-in-one launcher for **Metal Gear Solid**, with built-in controller support and a separate controller mapper.

This project was made with a combination of **AI assistance, trial and error, and a lot of testing**.

> ⚠️ **This project is still in testing**, particularly the controller mapping and importing of controller mappings.

## What is MGS Master Launcher?

MGS Master Launcher is a simple launcher that brings together the **Metal Gear Solid games from both Master Collections**, along with games that aren't included in either collection, allowing you to launch them all from one place.

The launcher gives you several ways to organise and filter the games, including:

- Show games from **Master Collection 1**
- Show games from **Master Collection 2**
- Show games that aren't included in either collection
- Change the order of the games
- Play in **original release order**
- Play in **story/timeline order**
- Navigate using either a **keyboard or controller**
- Import different controller mappings
- Display the required keyboard/controller buttons at the bottom of the launcher
- **Hide uninstalled games** (`H`, controller `Y`/`Triangle`, or the *HIDE UNINSTALLED* button)
- **Game Folders page** (`Ctrl+O`/`F2`, or the *GAME FOLDERS* button) to scan for games anywhere on disk

### Game folders

The launcher detects installs from Steam's own libraries automatically. To find
games anywhere else, open the **GAME FOLDERS** page, choose **SCAN A FOLDER**,
browse to a drive, your games folder or a Wine/Proton prefix, and choose
**SCAN THIS FOLDER**. It searches that folder and **every sub folder** for:

- Metal Gear game executables (e.g. `METAL GEAR SOLID2.exe`, `mgs4.exe`,
  `mgsvtpp.exe`, and the older PC ports' `mgsi.exe`, `mgs2_sse.exe`, `MetalGear.exe`) — each game found is marked installed; and
- Steam libraries (folders containing `steamapps`) — added so every game in
  them is detected.

Copies Steam already has installed keep launching through Steam. Copies Steam
doesn't know about are started from their own executable (through `wine` on
Linux). Symlinks aren't followed, and the scan can be cancelled. If nothing is
found you can pick which game the folder contains.

The page is part of the launcher itself (same background, artwork and theme)
and works with keyboard, mouse or controller:

| | Keyboard | Controller |
|---|---|---|
| Move | Arrow keys | D-pad |
| Select / open | Enter | A |
| Parent folder | Backspace | LB |
| Switch list / actions | Left / Right, Tab | D-pad left/right, RB |
| Scan | S | Start |
| Remove folder | Delete | — |
| Back | Esc | Back / View |

### Choosing a game's .exe

For a game installed anywhere else, open **GAME FOLDERS** and choose
**CHOOSE GAME .EXE** (or press `E` on the game list to set the selected game),
then browse to its `.exe`. A chosen `.exe` is always used to launch that game,
ahead of scanned folders and Steam. On the Linux build, Windows games are
started inside the Wine prefix they live in (with `umu-run` for Proton/Lutris
prefixes when available, otherwise `wine`).

Folders can be removed again from the same window. These options are saved to
`launcher_settings.json` beside the launcher.

The launcher has currently been tested with:

- Nintendo Switch Pro Controller
- Xbox Series Controller
- DualSense Controller

## Included Files

The project consists of two main programs:

### MGS Master Launcher

The main launcher used to browse and start your Metal Gear Solid games.

You can use either a **keyboard or controller** to navigate the launcher and start your games.

The launcher also supports importing controller mappings created using the Controller Mapper.

### Controller Mapper

The Controller Mapper allows you to configure a controller and create the files required by the launcher.

Connect your controller, follow the on-screen instructions, and the mapper will create the required:

- `.txt` file
- `.json` file

These files can then be imported into the MGS Master Launcher.

This allows you to create different mappings for different controllers.

## Download & Installation

If you're downloading the compiled version:

1. Download the ZIP file.
2. Extract the ZIP to a location of your choice.
3. Run the appropriate `.exe` file.

There is no complicated installation process required.

### Steam Deck

If you're using this on a Steam Deck, make sure **PeaZip** is installed from the Discover store before extracting the ZIP.

Depending on how the ZIP is extracted, the files can sometimes end up outside of their intended folder instead of keeping the `.exe` and its required files together.

I'm aware of this and will look into improving the packaging/extraction process.

## Using the Controller Mapper

1. Connect your controller.
2. Launch the **Controller Mapper**.
3. Follow the instructions displayed on screen.
4. Complete the controller mapping.
5. The mapper will generate the required `.txt` and `.json` files.
6. Import the generated mapping into the **MGS Master Launcher**.

The intention is that you can create and save separate mappings for different controllers and switch between them when required.

## Using the Launcher

1. Launch **MGS Master Launcher**.
2. Select the games you want displayed using the available filters.
3. Choose your preferred game order.
4. Navigate using your keyboard or controller.
5. Select a game to launch it.

The launcher displays the relevant keyboard/controller buttons at the bottom of the screen to make navigation easier.

## Source Code

You can either download the compiled version or download the source files.

If you're downloading the source:

1. Download/clone the source folder.
2. Run the included `.bat` file.
3. The batch file will create the required ZIP/EXE package.

## Current Status

🚧 **Still in testing**

The main areas currently being tested are:

- Controller detection
- Controller mapping
- Importing controller mappings
- Different controller types
- General launcher functionality
- Steam Deck compatibility

### Planned Additions

I also plan to add the following games to the launcher in future:

- **Metal Gear Solid Δ: Snake Eater**
- **Metal Gear Survive**
- **Metal Gear Rising: Revengeance**

These will be added in a future update.
## Reporting Issues

If you find a problem, please report it so I can investigate and hopefully get it fixed.

When reporting an issue, please include:

- A description of what went wrong
- What you were trying to do when the problem occurred
- Which controller you were using, if applicable
- Which version of the launcher you are using
- Any error messages you received

### Controller Mapping Issues

If you're reporting a problem with **controller mapping or importing a controller mapping**, please attach the mapping files generated by the Controller Mapper where possible.

In particular, please include the generated:

- `.txt` mapping file
- `.json` mapping file

These files will make it much easier to reproduce and investigate controller-related problems.

**Please remove any personal or sensitive information before attaching files.**

## Suggestions & Improvements

Suggestions are welcome!

If you have an idea for something that could be added, changed, or improved, feel free to open an issue and let me know.

I'm particularly interested in feedback on:

- Launcher layout
- Game sorting/filtering
- Controller support
- Controller mapping
- Steam Deck support
- Additional Metal Gear games
- General usability



## Disclaimer

This project is a launcher/management tool and does **not** include the Metal Gear Solid games themselves.

You must own and install the games separately.

---

### Thanks for testing!

This project is still a work in progress, so feedback, bug reports and suggestions are very welcome.

If you come across an issue, **please report it rather than assuming it's just a problem on your end** — the more information I have, the easier it is for me to investigate and improve the launcher.
