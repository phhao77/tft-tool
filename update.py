"""Script cập nhật dữ liệu meta TFT (dùng cho GitHub Actions hoặc chạy tay)."""
import json, sys
import server


def main():
    res = server.update_all()
    print(json.dumps(res, ensure_ascii=False, indent=2))
    set_err = isinstance(res.get("set"), dict) and "error" in res["set"]
    comp_err = isinstance(res.get("comps"), dict) and "error" in res["comps"]
    if set_err and comp_err:
        sys.exit(1)


if __name__ == "__main__":
    main()
