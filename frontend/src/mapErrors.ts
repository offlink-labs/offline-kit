/** Keep deployment failures distinct from unavailable user data. */
export function regionalMapError(status:number, detail:string):string {
  if(status===404 && detail==='Not Found') return 'The regional map service is not active. Restart the local app server, then refresh this page. Your map files do not need restoring.';
  if(status===401) return 'Your local app session needs signing in again. Refresh this page and use the login shown by the app server.';
  if(status===404) return 'The registered regional map could not be opened. Check that the SSD and converted GeoPackage are available, then retry.';
  if(status===409) return 'The regional GeoPackage could not be read or changed during access. Check the converted file and retry.';
  return 'The regional map service is unavailable. Retry shortly or restart the local app server.';
}
