import json

path = "webcam/gallery.json"
g = json.load(open(path))

print("Before:", {name: len(v) for name, v in g.items()})

# Keep only Haseeb, and add the new "Friend" pictures into him
new = {"Haseeb": g.get("Haseeb", []) + g.get("Friend", [])}

json.dump(new, open(path, "w"))
print("After:", {name: len(v) for name, v in new.items()})