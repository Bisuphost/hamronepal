def delete_wallet_file(sender, instance, **kwargs):
    if instance.file:
        instance.file.storage.delete(instance.file.name)
