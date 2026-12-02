<#
.SYNOPSIS
    Enregistre les 6 microservices dans le Service Registry de l'API Gateway.

.DESCRIPTION
    LAB 5 - Probleme 2. Envoie un POST /registry/register pour chaque service
    avec son adresse de depart, puis affiche le contenu du registre
    (GET /registry/services) pour verifier l'enregistrement.

    La gateway doit etre demarree avant de lancer ce script :
        cd gateway
        python -m uvicorn main:app --port 8080

.PARAMETER GatewayUrl
    Adresse de la gateway. Par defaut http://localhost:8080.

.PARAMETER Only
    N'enregistre qu'un seul service (nom logique, ex. catalog-service).

.PARAMETER Address
    Remplace l'adresse du service choisi avec -Only. Sert a la relocalisation :
        .\register_all.ps1 -Only catalog-service -Address http://localhost:9192

.EXAMPLE
    .\register_all.ps1
    Enregistre les 6 services sur leurs ports de depart.

.EXAMPLE
    .\register_all.ps1 -Only catalog-service -Address http://localhost:9192
    Met a jour la seule adresse du Catalog apres son redemarrage sur 9192.
#>
[CmdletBinding()]
param(
    [string] $GatewayUrl = "http://localhost:8080",
    [string] $Only,
    [string] $Address
)

$ErrorActionPreference = "Stop"

# --- Adresses de depart des 6 microservices -------------------------------
# L'ordre suit celui des ports. Ces adresses ne sont PAS lues par la gateway
# au demarrage : c'est ce script qui les lui transmet.
$Services = [ordered]@{
    "auth-service"      = "http://localhost:8081"
    "catalog-service"   = "http://localhost:8082"
    "inventory-service" = "http://localhost:8083"
    "orders-service"    = "http://localhost:8084"
    "payments-service"  = "http://localhost:8085"
    "shipping-service"  = "http://localhost:8086"
}

$GatewayUrl = $GatewayUrl.TrimEnd("/")

# --- Selection : tout, ou un seul service ---------------------------------
if ($Only) {
    if (-not $Services.Contains($Only) -and -not $Address) {
        Write-Host "Service inconnu : $Only" -ForegroundColor Red
        Write-Host "Noms acceptes : $($Services.Keys -join ', ')"
        Write-Host "Pour un nouveau service, fournissez aussi -Address."
        exit 1
    }
    if ($Address) {
        $chosen = $Address
    }
    else {
        $chosen = $Services[$Only]
    }
    $target = [ordered]@{}
    $target[$Only] = $chosen
    $Services = $target
}
elseif ($Address) {
    Write-Host "-Address ne s'utilise qu'avec -Only." -ForegroundColor Red
    exit 1
}

# --- La gateway repond-elle ? ---------------------------------------------
try {
    $health = Invoke-RestMethod -Uri "$GatewayUrl/health" -Method Get -TimeoutSec 5
    Write-Host "Gateway joignable sur $GatewayUrl (status : $($health.status))" -ForegroundColor Green
}
catch {
    Write-Host "Gateway injoignable sur $GatewayUrl" -ForegroundColor Red
    Write-Host "Demarrez-la d'abord :  cd gateway ; python -m uvicorn main:app --port 8080"
    exit 1
}

Write-Host ""
Write-Host "--- Enregistrement ---" -ForegroundColor Cyan

$failed = 0
foreach ($name in $Services.Keys) {
    $addr = $Services[$name]
    $body = @{ name = $name; address = $addr } | ConvertTo-Json -Compress

    try {
        $result = Invoke-RestMethod -Uri "$GatewayUrl/registry/register" `
            -Method Post -ContentType "application/json" -Body $body -TimeoutSec 5
        Write-Host ("  OK    {0,-18} -> {1}" -f $name, $result.address) -ForegroundColor Green
    }
    catch {
        $failed++
        Write-Host ("  ECHEC {0,-18} -> {1} : {2}" -f $name, $addr, $_.Exception.Message) -ForegroundColor Red
    }
}

# --- Verification : contenu du registre -----------------------------------
Write-Host ""
Write-Host "--- GET /registry/services ---" -ForegroundColor Cyan

try {
    $registry = Invoke-RestMethod -Uri "$GatewayUrl/registry/services" -Method Get -TimeoutSec 5
    $registry | ConvertTo-Json -Depth 5
}
catch {
    Write-Host "Lecture du registre impossible : $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

Write-Host ""
if ($failed -gt 0) {
    Write-Host "$failed enregistrement(s) en echec." -ForegroundColor Red
    exit 1
}
Write-Host "Tous les services demandes sont enregistres." -ForegroundColor Green
