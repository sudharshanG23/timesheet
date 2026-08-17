import os

def fix_venv(root_dir):
    for root, dirs, files in os.walk(root_dir):
        for file in files:
            if file.endswith(".py"):
                file_path = os.path.join(root, file)
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        content = f.read()
                    
                    if "ProjectClient" in content:
                        print(f"Fixing {file_path}")
                        new_content = content.replace("ProjectClient", "Client")
                        with open(file_path, "w", encoding="utf-8") as f:
                            f.write(new_content)
                except Exception as e:
                    print(f"Error fixing {file_path}: {e}")

if __name__ == "__main__":
    venv_dir = os.path.join(os.getcwd(), "venv")
    fix_venv(venv_dir)
