// Run with macOS JavaScript for Automation. Both arguments naming files use
// volfs paths backed by open descriptors for a document handoff.
ObjC.import('AppKit');
ObjC.import('Security');
ObjC.import('stdlib');

function run([appPath, requirementText, documentPath]) {
    const app = $.NSURL.fileURLWithPath(appPath).fileReferenceURL;
    const code = Ref();
    const requirement = Ref();
    const flags = $.kSecCSCheckAllArchitectures | $.kSecCSStrictValidate | $.kSecCSNoNetworkAccess;
    if (app.isNil() || $.SecStaticCodeCreateWithPath(app, 0, code) !== 0 ||
        $.SecRequirementCreateWithString($(requirementText), 0, requirement) !== 0 ||
        $.SecStaticCodeCheckValidity(code[0], flags, requirement[0]) !== 0) {
        $.exit(77);
    }
    if (documentPath) {
        const document = $.NSURL.fileURLWithPath(documentPath).fileReferenceURL;
        const error = Ref();
        if (document.isNil()) {
            throw Error('Document is unavailable');
        }
        const opened = $.NSWorkspace.sharedWorkspace.openURLsWithApplicationAtURLOptionsConfigurationError(
            $([document]), app, 0, $({}), error);
        if (opened.isNil()) {
            throw Error('Document handoff failed');
        }
    }
}
