-- Selection only. Python validates the chosen folder; discovery remains explicit.
on run
    try
        set chosenFolder to choose folder with prompt "Choose a folder to search for local repositories"
        return POSIX path of chosenFolder
    on error number -128
        return ""
    end try
end run
