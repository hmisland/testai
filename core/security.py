import keyring

SERVICE = "DeepSeekBrowserAutomation"


class CredentialStore:
    def get(self, account_id):
        try:
            return keyring.get_password(SERVICE, account_id)
        except Exception:
            return None

    def set(self, account_id, password):
        keyring.set_password(SERVICE, account_id, password)

    def delete(self, account_id):
        try:
            keyring.delete_password(SERVICE, account_id)
        except Exception:
            pass
