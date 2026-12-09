$root = "C:\Users\USER\MSOA-E-com-Demo"
$py = "$root\venv\Scripts\python.exe"

$services = @(
  @{ n = "Auth";           d = "auth";      c = "-m uvicorn main:app --port 8081 --reload" },
  @{ n = "Catalog";        d = "catalog";   c = "-m uvicorn main:app --port 8082 --reload" },
  @{ n = "Inventory REST"; d = "inventory"; c = "-m uvicorn main:app --port 8083 --reload" },
  @{ n = "Inventory gRPC"; d = "inventory"; c = "grpc_server.py" },
  @{ n = "Orders";         d = "orders";    c = "-m uvicorn app.main:app --port 8084 --reload" },
  @{ n = "Analytics";      d = "analytics"; c = "-m uvicorn main:app --port 8087 --reload" }
)

foreach ($s in $services) {
  Start-Process powershell -ArgumentList "-NoExit", "-Command", "`$host.UI.RawUI.WindowTitle='$($s.n)'; Set-Location '$root\$($s.d)'; & '$py' $($s.c)"
}