from complain_track.cli import main

if __name__ == "__main__":
    # RETURN THE CLI'S STATUS CODE TO THE SHELL SO SCRIPTS CAN DETECT SUCCESS OR FAILURE.
    raise SystemExit(main())


