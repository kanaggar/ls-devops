class DBUtils:
    def format_item(self, pk_prefix, pk_value, sk_prefix, sk_value, **kwargs):
        item = {
            'pk': f"{pk_prefix}#{pk_value}",
            'sk': f"{sk_prefix}#{sk_value}"
        }
        item.update(kwargs)
        return item
    
    def strip_prefix(self,item):
        for key in ['pk', 'sk']:
            if key in item:
                item[key] = item[key].split('#', 1)[1]
        return item
    
    def format_user_groups(self, user_groups):
        formatted_user_groups = []
        for key in user_groups:
            formatted_user_groups.append(f"GROUP#{key}")
        return formatted_user_groups
