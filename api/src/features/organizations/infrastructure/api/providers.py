"""Casos de uso que consumen los routers de `organizations`; `bootstrap` rellena `app.state`."""
from shared.infrastructure.http.providers import use_case


provide_create_organization = use_case("create_organization")
provide_get_organization = use_case("get_organization")
provide_list_organizations = use_case("list_organizations")
provide_restore_organization = use_case("restore_organization")
provide_transfer_ownership = use_case("transfer_ownership")
