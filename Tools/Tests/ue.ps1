$script:uri='http://127.0.0.1:8000/mcp'; $script:h=@{Accept='application/json, text/event-stream'}
$r=Invoke-WebRequest $uri -Method Post -Headers $h -ContentType 'application/json' -UseBasicParsing -TimeoutSec 20 -Body '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"setup-test","version":"1.0"}}}'
$h['Mcp-Session-Id']=$r.Headers['Mcp-Session-Id']; $h['MCP-Protocol-Version']='2025-06-18'
$null=Invoke-WebRequest $uri -Method Post -Headers $h -ContentType 'application/json' -UseBasicParsing -TimeoutSec 20 -Body '{"jsonrpc":"2.0","method":"notifications/initialized"}'
function Invoke-Ue($name,$a){ $b=@{jsonrpc='2.0';id=2;method='tools/call';params=@{name=$name;arguments=$a}}|ConvertTo-Json -Depth 12
 $r=Invoke-RestMethod $uri -Method Post -Headers $h -ContentType 'application/json' -TimeoutSec 45 -Body $b
 if($r -is [string]){return $r}; if($r.error){return "ERROR "+($r.error|ConvertTo-Json -Depth 6)}; $r.result.content }

function Use-Tool($set,$tool,$a){ (Invoke-Ue 'call_tool' @{toolset_name=$set;tool_name=$tool;arguments=$a}).text }
function Run-Py($file){ Use-Tool 'editor_toolset.toolsets.python_scripting.PythonScriptingTools' 'execute_python' @{script=@{content=[IO.File]::ReadAllText($file);language='Python'}} }

function Save-Shot($out){ $c=Invoke-Ue 'call_tool' @{toolset_name='EditorToolset.EditorAppToolset';tool_name='CaptureEditorImage';arguments=@{}}
 $i=$c | ? { $_.type -eq 'image' } | Select -First 1; if($i){ [IO.File]::WriteAllBytes($out,[Convert]::FromBase64String($i.data)); "saved $out" } else { $c | ConvertTo-Json -Depth 4 } }

function Use-Tool($set,$tool,$a){ for($n=0;$n -lt 25;$n++){ $r=(Invoke-Ue 'call_tool' @{toolset_name=$set;tool_name=$tool;arguments=$a}).text; if("$r" -notmatch '^Not run: the Unreal Editor is running a slow task'){ return $r }; Start-Sleep -Milliseconds 800 }; $r }
