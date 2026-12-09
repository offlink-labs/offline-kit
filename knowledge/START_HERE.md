# Start Here · Your first five minutes with Offline Kit

Imagine you’ve just switched on airplane mode. What would you like to have brought with you? Offline Kit keeps a searchable library on your drive and lets you ask a local AI about what you’ve saved. Let’s try it with a train ticket.

### Before you go offline

If you’re reading this inside Offline Kit on your Mac, you’re ready. Keep the kit drive plugged in and the app’s Terminal window open.

Opening this as a standalone file? Follow [Getting Started](../GETTING_STARTED.md) in the project folder to set up and launch the app while you’re online. For this exercise, place this file in the project’s `knowledge` folder and run `make index` from the project folder in a second Terminal window. Leave the first window running.

### Find your platform

1. Read the little ticket below. Then turn off Wi-Fi on your Mac when you’re ready. If you also use Ethernet, disconnect it for the test.
2. In Offline Kit, open **Search** and type **Moonberry Express**. Open the result for **Start Here** and find the ticket again.
3. Which platform does the train leave from? If you can read the platform number with the internet disconnected, you’ve just retrieved a document from your own kit.

> **Moonberry Express · Saturday excursion**
>
> Meet under the blue clock on platform 7. The train leaves at 09:40. Bring your ticket and something to read.

**Can’t find the ticket?** Open **Library** and look for `START_HERE.md`. You can also read it directly from `offline-kit/knowledge/START_HERE.md` in Finder. If it’s on the drive but missing from Search, run `make index` from the project folder, then search again. You can reconnect whenever you like.

### Ask your kit (optional)

With Wi-Fi still off and a local model ready, open **Chat** and ask **“Where should I meet the Moonberry Express, and when does it leave?”** Compare the reply and its cited passage with the ticket. A useful answer gives you the blue clock, platform 7, and 09:40. If Chat can’t find a matching passage, you can still read the ticket in Search. For model setup, see [Local chat](../docs/ai/local-chat.md).

### What would you take on your next trip?

- **Something of your own.** Copy a recipe, itinerary, or project note into `knowledge` as a text or Markdown file. Run `make index`, then search for a phrase you remember. [Search your library](../docs/knowledge/search.md)
- **A reference collection.** While online, open **Download** and review a pack and its size. Once installed and indexed, try the same offline check with a passage you care about. [Content packs](../docs/CONTENT.md)
- **A local model.** Choose and prepare a model while connected so you can ask questions on the road. [Local models](../docs/ai/models.md)
