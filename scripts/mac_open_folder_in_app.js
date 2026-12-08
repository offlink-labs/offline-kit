// Pass one selected folder to one user-selected app through LaunchServices.
// No shell, terminal, project command, or repository code is invoked here.
ObjC.import('AppKit');

function run([appPath, folderPath]) {
    const app = $.NSURL.fileURLWithPath(appPath).fileReferenceURL;
    const folder = $.NSURL.fileURLWithPath(folderPath).fileReferenceURL;
    if (app.isNil() || folder.isNil()) {
        throw Error('The selected app or repository folder is unavailable');
    }
    const error = Ref();
    const opened = $.NSWorkspace.sharedWorkspace.openURLsWithApplicationAtURLOptionsConfigurationError(
        $([folder]), app, 0, $({}), error);
    if (opened.isNil()) {
        throw Error('The selected app could not open the repository folder');
    }
}
