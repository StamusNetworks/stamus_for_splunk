[config]
api_key = <value>
* The user token generated on Stamus Clear.

base_url = <value>
* The base URL of Stamus Clear.

check_tls = <value>
* A boolean (yes|no) to indicate if TLS certificates should be checked when connecting to Stamus Clear.

tenant = <value>
* The tenant name to connect to in Stamus Clear. If not set, no tenant will be used.

license_key = <value>
* The license key to use for Stamus Clear. It is used to fetch Newly Registered Domain (NRD). If not set, NRD will not be used.

proxy_url = <value>
* URL of the HTTP proxy to use to fetch Newly Registered Domains, for example http://proxy.example.com:3128.
* Credentials can be embedded (http://user:password@proxy.example.com:3128) or set with proxy_username and proxy_password.
* Only used for the NRD fetch. If not set, the HTTPS_PROXY environment variable (for example set in splunk-launch.conf) is used if present.

proxy_username = <value>
* Username for proxy authentication. Ignored if proxy_url already contains credentials.

proxy_password = <value>
* Password for proxy authentication. It is stored in clear text, so restrict the permissions of local/ssp.conf.
