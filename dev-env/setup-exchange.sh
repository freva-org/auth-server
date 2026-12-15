#!/usr/bin/env sh
# Adds what token exchange needs to the freva realm, which is downloaded
# from freva-service-config and so can't carry it in its export:
#
#   freva-caller     a confidential client (secret "caller-secret") with
#                    standard token exchange on
#   hpc-gateway      a client standing for another service
#   hpc-gateway-aud  a client scope with an audience mapper for hpc-gateway,
#                    optional on freva-caller
#
# The second identity provider, the partner realm, is imported from
# keycloak/import/partner-realm.json. Safe to run again: what exists stays.
set -eu

KEYCLOAK_HOST=${KEYCLOAK_HOST:-localhost:8080}
ADMIN_USER=${KEYCLOAK_ADMIN:-keycloak}
ADMIN_PASSWORD=${KEYCLOAK_ADMIN_PASSWORD:-secret}
REALM=freva
BASE="http://$KEYCLOAK_HOST/admin/realms/$REALM"

echo "Waiting for Keycloak to become available ..."
until curl -s -o /dev/null -w "%{http_code}" "http://$KEYCLOAK_HOST/realms/$REALM/.well-known/openid-configuration" | grep -q "^200$"; do
    sleep 2
done

TOKEN=$(curl -s \
  -d "username=$ADMIN_USER" -d "password=$ADMIN_PASSWORD" \
  -d grant_type=password -d client_id=admin-cli \
  "http://$KEYCLOAK_HOST/realms/master/protocol/openid-connect/token" | jq -r .access_token)
if [ -z "$TOKEN" ] || [ "$TOKEN" = "null" ]; then
  echo "Failed to get an admin token"
  exit 1
fi

api() {  # api METHOD PATH [JSON]: prints the HTTP status
  curl -s -o /dev/null -w "%{http_code}" -X "$1" "$BASE$2" \
    -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
    -d "${3:-}"
}

create() {  # create PATH JSON: 201 created, 409 there already
  status=$(api POST "$1" "$2")
  case $status in
    201|409) ;;
    *) echo "POST $1 failed: HTTP $status"; exit 1 ;;
  esac
}

create /clients '{
  "clientId": "hpc-gateway",
  "description": "Stands for another service: the audience of exchanged tokens.",
  "publicClient": false,
  "standardFlowEnabled": false,
  "directAccessGrantsEnabled": false
}'
create /clients '{
  "clientId": "freva-caller",
  "description": "A confidential client that may exchange tokens.",
  "publicClient": false,
  "secret": "caller-secret",
  "standardFlowEnabled": true,
  "directAccessGrantsEnabled": true,
  "redirectUris": ["http://localhost:7777/*"],
  "webOrigins": ["+"],
  "attributes": {
    "standard.token.exchange.enabled": "true",
    "oauth2.device.authorization.grant.enabled": "true"
  }
}'
create /client-scopes '{
  "name": "hpc-gateway-aud",
  "protocol": "openid-connect",
  "attributes": {"include.in.token.scope": "true"},
  "protocolMappers": [{
    "name": "hpc-gateway audience",
    "protocol": "openid-connect",
    "protocolMapper": "oidc-audience-mapper",
    "config": {"included.client.audience": "hpc-gateway", "access.token.claim": "true"}
  }]
}'

CALLER=$(curl -s "$BASE/clients?clientId=freva-caller" \
  -H "Authorization: Bearer $TOKEN" | jq -r '.[0].id')
SCOPE=$(curl -s "$BASE/client-scopes" \
  -H "Authorization: Bearer $TOKEN" | jq -r '.[] | select(.name == "hpc-gateway-aud") | .id')
status=$(api PUT "/clients/$CALLER/optional-client-scopes/$SCOPE")
case $status in
  2*) ;;
  *) echo "Adding the hpc-gateway-aud scope to freva-caller failed: HTTP $status"; exit 1 ;;
esac

echo "Token exchange: freva-caller (secret caller-secret), hpc-gateway, scope hpc-gateway-aud"
