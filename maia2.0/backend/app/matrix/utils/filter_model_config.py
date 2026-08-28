def filter_model_config(model_configs_list , agent_data):
    for model_config in model_configs_list:
        if model_config.get(agent_data):
            return model_config.get(agent_data)
    raise ValueError(f"Requested model {agent_data}not found")