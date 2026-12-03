# Shows the administrator setup code of the live site, read from your own private Vercel log. Nothing is stored.
$status = Invoke-RestMethod https://manufacturing-intelligence-iota.vercel.app/api/auth/status
if ($status.has_users) { Write-Host "An account already exists. The setup code is no longer needed."; exit }
Write-Host "Reading the log, please wait..."
$log = cmd /c "npx --yes vercel logs --environment production --since 45m --query `"Setup code`" --limit 20 --cwd D:\Apoorv < nul 2>&1" | Out-String
$m = [regex]::Match($log, 'administrator account: ([0-9a-f]{5}(-[0-9a-f]{5}){3})')
if ($m.Success) { Write-Host "`nYour setup code:  $($m.Groups[1].Value)`n" } else { Write-Host "Not in the recent log. Redeploy with:  npx vercel --prod --cwd D:\Apoorv   then run this again." }
