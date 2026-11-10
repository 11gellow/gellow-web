"""Select a public frontend file without filesystem or HTTP work."""


def choose_frontend_file(path: str, asset_exists: bool) -> str | None:
    if path == "":
        return "index.html"
    elif asset_exists == True:
        return path
    else:
        return None
