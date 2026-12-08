-- Choose from apps registered with macOS. Selection does not launch the app.
on run
    try
        set chosenApp to choose application with prompt "Choose an installed IDE or coding app. Review its project trust prompts."
        return POSIX path of (path to chosenApp)
    on error number -128
        return ""
    end try
end run
