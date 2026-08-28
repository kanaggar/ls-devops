
def filter_model_config(model_configs_list , request):
    for model_config in model_configs_list:
        if model_config.get(request.overrides.get("model")):
            return model_config.get(request.overrides.get("model"))
    raise ValueError(f"Requested model {request.overrides.get('model')}not found")