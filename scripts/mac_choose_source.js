ObjC.import('AppKit');
function run(argv) {
    const application = $.NSApplication.sharedApplication;
    application.setActivationPolicy($.NSApplicationActivationPolicyAccessory);
    const panel = $.NSOpenPanel.openPanel;
    panel.canChooseFiles = true;
    panel.canChooseDirectories = true;
    panel.allowsMultipleSelection = false;
    panel.directoryURL = $.NSURL.fileURLWithPath(argv[0]);
    panel.prompt = 'Select';
    panel.message = 'Choose a source file or folder on this SSD.';
    application.activateIgnoringOtherApps(true);
    if (panel.runModal !== $.NSModalResponseOK) return '';
    return ObjC.unwrap(panel.URL.path);
}
