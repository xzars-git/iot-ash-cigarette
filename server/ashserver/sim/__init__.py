"""Simulation mode (ASH_SIM=1): a virtual robot on the real MQTT contract, and the real webcam seen from it.

    world.py   the robot pose and swept spots (desk frame = the paper marker)
    robot.py   SimRobot: its own MQTT client, moves the World at robot speed
    vision.py  SimVision: real measurements turned into targets from the virtual robot
"""
