# Add Your First File

What’s one thing you’d like to have handy when the Wi-Fi drops? Pick a recipe, a packing list, or a few lines of project notes. In this exercise you’ll save a copy to your kit, then find it using words from inside the file.

## 1. Pick a note

Start with a short plain-text (`.txt`) or Markdown (`.md`) file. Choose one with a line you’ll recognize. If you’re starting from scratch on a Mac, open TextEdit, start a new document, choose **Format → Make Plain Text**, and write a few lines about something you want to remember. Save it as `my-first-note.txt`.

## 2. Copy it to your kit

In Finder, open your kit drive, then **offline-kit → knowledge → docs**. Copy your file into that folder. Keep the drive plugged in.

## 3. Make it searchable

Setup indexed the files that came with your kit. After you add or edit a document, refresh the index so Search can find the new text. You can do this offline.

Leave the app running. In a second Terminal window, type `cd` followed by a space, drag the `offline-kit` folder from Finder into Terminal, and press **Return**. Then run

```sh
make index
```

Wait for the `Catalog: total` summary and check that it ends in `errors 0`.

## 4. Find it offline

Disconnect from the internet, return to Offline Kit, and open **Search**. Type two or three distinctive words from the body of your note. Open the result with your filename and read the line around the match. When you recognize your own words, you’ve found your first personal file offline.

**No match?** Check in Finder that the copy is inside the kit’s `knowledge/docs/` folder and ends in `.txt` or `.md`. Run the index command again, then search for a single distinctive word from the note.

**Try it again later.** Edit the copy on the drive, add one memorable word, and refresh the index. Search for that word to find the updated version. [More about searching your library](../docs/knowledge/search.md)
