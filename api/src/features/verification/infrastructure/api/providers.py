"""Casos de uso que consumen los routers de `verification`; `bootstrap` rellena `app.state`."""
from shared.infrastructure.http.providers import use_case


provide_launch_verification = use_case("launch_verification")
provide_cancel_verification = use_case("cancel_verification")
provide_get_task_status = use_case("get_task_status")
provide_get_verification_result = use_case("get_verification_result")
provide_get_verification_history = use_case("get_verification_history")
provide_create_template = use_case("create_template")
provide_list_templates = use_case("list_templates")
provide_get_template = use_case("get_template")
provide_update_template = use_case("update_template")
provide_archive_template = use_case("archive_template")
provide_clone_template = use_case("clone_template")
provide_create_profile = use_case("create_profile")
provide_update_profile = use_case("update_profile")
provide_get_profile = use_case("get_profile")
provide_list_profiles = use_case("list_profiles")
provide_delete_profile = use_case("delete_profile")
provide_add_rule = use_case("add_rule")
provide_update_rule = use_case("update_rule")
provide_delete_rule = use_case("delete_rule")
provide_reload_custom_rules = use_case("reload_custom_rules")
