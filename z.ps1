$allArgs = $args -join " "

$pythonOutput = & python C:\path\to\script\zoxide.py $allArgs

if ($pythonOutput) {
    Set-Location -Path "$pythonOutput"
}