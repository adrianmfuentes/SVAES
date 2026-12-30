"""Casos de uso que consumen los routers de `feedback`; `bootstrap` rellena `app.state`."""
from shared.infrastructure.http.providers import use_case


provide_submit_feedback = use_case("submit_feedback")
provide_list_public_feedback = use_case("list_public_feedback")
