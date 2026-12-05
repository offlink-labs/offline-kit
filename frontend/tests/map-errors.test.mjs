import {test} from 'node:test';
import assert from 'node:assert/strict';
import {regionalMapError} from '../src/mapErrors.ts';
test('missing API route asks for a server restart, not restoring data',()=>{
 assert.match(regionalMapError(404,'Not Found'),/Restart the local app server/);
 assert.match(regionalMapError(404,'Not Found'),/files do not need restoring/);
});
test('missing file and unauthenticated session get distinct recovery',()=>{
 assert.match(regionalMapError(404,'Catalog file unavailable or unsafe'),/converted GeoPackage/);
 assert.doesNotMatch(regionalMapError(404,'Catalog file unavailable or unsafe'),/service is not active/);
 assert.match(regionalMapError(401,'Browser login required'),/signing in/);
 assert.match(regionalMapError(409,'unsupported'),/could not be read/);
});
