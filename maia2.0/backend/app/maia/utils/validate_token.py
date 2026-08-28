import jwt
from core.events import global_configs


def fetch_user_details(decoded_token):
    global_config = global_configs.get("global_config_container")
    grp_table = global_config.repository.database.Table(global_config.app_config.GRP_TAB)
    items = grp_table.scan()["Items"]

    # Initialize the result dictionary
    result = {
        "client_app_config": {
            "primary_title": global_config.app_config.APP_PRIMARY_TITLE,
            "secondary_title": global_config.app_config.APP_SECONDARY_TITLE,
        },
        "workflows_enabled": False,
        "departments": [], # Contains all the departments that the user is part of, along with all its attributes from groups table.
        "user_info": {
            "name": decoded_token.get("username"),
            "id": decoded_token.get("user_id"),
            "email": decoded_token.get("user_email"),
        },
        "isAdvancedUser": global_config.app_config.USER_GROUP_ADVANCED in decoded_token.get("groups", []),
        "image_generation_enabled": global_config.app_config.IMAGE_GENERATION_ENABLED,
        "streaming_enabled" :  global_config.app_config.API_GATEWAY_STREAMING_ENABLED,
        "translation_enabled": global_config.app_config.TRANSLATION_ENABLED,
        "kb_internet_search_enabled": global_config.app_config.KB_INTERNET_SEARCH_ENABLED,
        "internet_search_enabled": global_config.app_config.INTERNET_SEARCH_ENABLED,
    }

    groups = set(decoded_token.get("groups", []))
    WORKFLOWS_ENABLED_APP_LEVEL = global_config.app_config.WORKFLOWS_ENABLED
    workflows_user_access = False

    for department in items:
        dept_grp = department.get("grp")
        
        if dept_grp and dept_grp in groups and dept_grp != global_config.app_config.DEFAULT_GROUP:
            isAdmin = department.get("grp-da") in groups
            dept_group_access = department.get("grp-access", [])
            
            result["departments"].append({
                "dpt": department.get("dpt"),
                "grp": dept_grp,
                "grp_kb": department.get("grp-kb") or None,
                "grp_access": dept_group_access,
                "isAdmin": isAdmin
            })

            # Check for workflow access
            if WORKFLOWS_ENABLED_APP_LEVEL and not workflows_user_access:
                workflows_user_access = "workflows" in dept_group_access
    
    result["departments"] = sorted(result["departments"], key=lambda x: (x["grp"] != global_config.app_config.CHAT_DEFAULT_GROUP, x["dpt"].lower()))
    result["workflows_enabled"] = workflows_user_access
    return result

def decode_token(
    id_token , access_token
):
    decoded_access_token = jwt.decode(
        access_token, key=None, options={"verify_signature": False}
    )
    decoded_id_token = jwt.decode(
        id_token, key=None, options={"verify_signature": False}
    )
    user_email = decoded_access_token.get("sub")
    user_id = decoded_id_token.get("sub")
    username = user_email.lower().split("@")[0]
    groups = decoded_id_token.get("groups", [])
    return {
        "groups": groups,
        "user_id": user_id,
        "username": username,
        "user_email": user_email,
    }

