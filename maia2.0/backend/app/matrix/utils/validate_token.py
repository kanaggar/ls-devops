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
        "workflows_enabled": global_config.app_config.WORKFLOWS_ENABLED,
        "groups": [],
        "departments": [],
        "user_info": {
            "name": decoded_token.get("username"),
            "id": decoded_token.get("user_id"),
            "email": decoded_token.get("user_email"),
        },
        "adminGrp": [],
        "isAdvancedUser": global_config.app_config.USER_GROUP_ADVANCED in decoded_token.get("groups", []),
        "image_generation_enabled": global_config.app_config.IMAGE_GENERATION_ENABLED,
        "departmentToGroupMap": {},
        "workflows_user_access": False,
        "workflows_admin_access": False,
    }

    groups = set(decoded_token.get("groups", []))
    admin_groups = set()
    workflows_access = False
    workflows_admin_access = False

    for department in items:
        dept_grp = department.get("grp")
        dept_grp_da = department.get("grp-da")
        dept_dpt = department.get("dpt")
        dept_group_access = department.get("grp-access", [])

        if dept_grp_da in groups:
            result["adminGrp"].append(dept_grp_da)
            admin_groups.add(dept_grp_da)

        if dept_grp in groups and dept_grp != global_config.app_config.DEFAULT_GROUP:
            result["groups"].append(dept_grp)
            result["departments"].append({
                "dpt": dept_dpt,
                "grp": dept_grp,
                "grp_kb": department.get("grp-kb") or None,
            })
            result["departmentToGroupMap"][dept_dpt] = dept_grp

            if "workflows" in dept_group_access:
                workflows_access = True
                if dept_grp_da in admin_groups:
                    workflows_admin_access = True

    # Sort departments by name
    result["departments"].sort(key=lambda x: x["dpt"].lower())
    
    # Set the final access flags
    result["workflows_user_access"] = workflows_access
    result["workflows_admin_access"] = workflows_admin_access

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

