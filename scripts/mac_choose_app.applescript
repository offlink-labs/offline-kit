-- Selection only. Python validates the returned bundle and saves nothing here.
on run
    try
        set chosenApp to choose file with prompt "Choose an installed application on this Mac or SSD" of type {"app"}
        return POSIX path of chosenApp
    on error number -128
        return ""
    end try
end run
