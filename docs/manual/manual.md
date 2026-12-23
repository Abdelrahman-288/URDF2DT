# URDF2DT user manual

Version {VERSION}

URDF2DT opens a robot described in a URDF or xacro file and works out how it moves: its DH table, where the tool goes, which joint values reach a point, the torques the motors need, and whether anything is hit on the way. It runs on your own computer, on Windows, macOS and Linux, and needs no internet connection.

## 1. Install and start

Download the file for your computer from <https://abdelrahman-288.github.io/URDF2DT/>.

| Computer | File | What to do |
| --- | --- | --- |
| Windows 10 or 11 | `URDF2DT-windows-x64-setup.exe` | Open it and follow the steps. No administrator password is needed. |
| Windows, without installing | `URDF2DT-windows-x64-portable.zip` | Extract the whole folder, then open `URDF2DT.exe` in it. |
| Mac with an Apple chip | `URDF2DT-macos-arm64.dmg` | Open it and drag URDF2DT to Applications. |
| Ubuntu or Debian | `URDF2DT-linux-x64.deb` | Install it with the software centre or `sudo apt install ./URDF2DT-linux-x64.deb`. |
| Other Linux | `URDF2DT-linux-x64.tar.gz` | Extract it and run `URDF2DT` in the folder. |

The first start can show a warning, because the app is not signed with a paid certificate. On Windows choose **More info**, then **Run anyway**. On a Mac open **System Settings**, **Privacy & Security**, and choose **Open Anyway**.

## 2. Open a robot

![The start screen](images/start.png)

- **Open the sample arm** opens a UR5, a good robot to learn with.
- **Browse** opens a `.urdf` or `.xacro` file from your computer. Keep the mesh files (`.stl`, `.dae`, `.obj`) where the robot's folder has them, or the robot is shown without its shape.
- **Recent** lists the robots you opened before.

If the file has mistakes that can be repaired, the app lists them and offers **Repair and open**. If the robot has several ends, such as an arm with a gripper, choose the tip link. Your file is never changed.

## 3. The Workspace

![The Workspace, with the sample arm](images/workspace.png)

The menu at the top has four groups: **Model**, **Simulate**, **Verify** and **Share**. The Workspace is the first screen of Model.

- Drag a **joint slider** to move one joint, or click it and use the arrow keys for small steps.
- Press **Move tool** or **Turn tool** and drag the arrows or rings at the tool: the joints follow.
- **Undo**, **Redo**, **Reset pose** and **Random pose** change the whole pose. **Save pose** keeps it for the Motion screen.
- Turn the view with the left mouse button, move it with the right one, and zoom with the wheel. **Fit view** brings the robot back.

The **DH table** is below the sliders. It gives a, α, d and the θ offset of every joint in the standard DH convention. Change the number of decimals, or radians to degrees, in Settings.

**Checks at this pose** warns when parts touch or nearly touch each other, when a joint is near its limit, and when the arm is in a singular pose, where the tool cannot move in every direction. Each part is split into a few convex pieces that together always contain it. A warning can therefore come slightly early, but a touch between them is not missed. Neighbouring parts, and parts that already touch in the starting pose, are not reported.

## 4. Put obstacles around the robot

![A table and a post around the robot; the parts that touch the post are red](images/obstacles.png)

Under **Around the robot**, press **+ Table**, **+ Wall**, **+ Box**, **+ Post** or **+ Ball**. Open an obstacle in the list to change its name, size, position and turn. Positions are measured in metres from the robot's base to the centre of the obstacle. Tick **Floor at the base** when the robot stands on the ground.

What the robot touches turns red, and the checks name it. Obstacles are remembered for each robot, and the Motion screen uses them too. The part of the robot that is fixed to the ground is not checked against them.

## 5. Plan and play a motion

![A motion that goes round the post](images/motion.png)

1. Save two or more poses in the Workspace, then open **Simulate**, **Motion**.
2. Choose the path. **Stop at each pose** is the simplest. **Pass smoothly through the poses** does not stop on the way. **Move the tool in straight lines** keeps the tool on a line between the poses.
3. Set the speed, as a share of each joint's limit, and the acceleration. The file does not give an acceleration limit, so take it from the robot's data sheet.
4. Tick **Find a way round collisions** to add poses that lead round the obstacles. This does not work for straight lines.
5. Press **Compute motion**, then **Play**.

The result lists every collision with its time, and shows position, speed, acceleration and torque for each joint. A straight line can be impossible: the app says how far along the line the arm gets stuck.

**Save as CSV** writes the motion as a table. **Save for ROS 2** writes a `trajectory_msgs/JointTrajectory` message in YAML. The app does not control a robot. Try a trajectory in simulation first, and follow the robot maker's safety rules before you use it on a real machine.

## 6. Kinematics

![Kinematics, with an inverse kinematics answer](images/kinematics.png)

**Forward kinematics** gives the position and turn of the tool at the current pose. For **inverse kinematics**, type where the tool should be and press **Solve**; tick **any orientation** when only the position matters. Press **Use** beside an answer to move the robot there. The **Jacobian** relates the joint speeds to the speed of the tool.

## 7. Dynamics and payload

![What each motor needs with 5 kg at the tool](images/payload.png)

**Compute** gives the mass matrix, the gravity torque and, if you fill in the fields, inverse and forward dynamics.

Under **Payload**, type a weight and the position of its centre, then press **Check the motors**. The app compares the torque each motor needs with the limit in the file, at this pose and at 1,500 random ones, and gives the heaviest weight every motor can hold.

These figures are for an arm that stands still. Moving needs more torque. Many robot files have rounded or invented torque limits and masses, so check them against the data sheet before you rely on the result.

If the file has no masses, the app can estimate them from the shapes. It then marks every result that uses the estimate.

## 8. Edit the robot

![A longer elbow and a heavier forearm](images/edited.png)

**Model**, **Edit robot** changes joint positions, limits and link masses, to see how another design would behave. Press **Apply changes** and every screen uses the changed robot. The drawn shapes keep their size.

**Save as a new URDF** keeps the design. Save it in the same folder as the original, so it finds its mesh files. **Go back to the file** drops the changes.

## 9. Simulation and vehicles

![The arm falling with its motors off](images/simulation.png)

**Simulate**, **Simulation** lets the arm fall with the motors off, or hold its pose with the motors on. **Balance** tells whether a robot that stands freely, such as a legged one, would tip over at this pose.

**Vehicles** has textbook models of a wheeled base, a drone and an underwater vehicle. They are for learning and have not been compared with real vehicles.

## 10. Analysis and comparing robots

![The points the tool can reach](images/analysis.png)

**Verify**, **Analysis** measures how freely the tool can move at this pose, and draws the points it can reach.

![Two arms side by side](images/compare.png)

**Compare** puts another robot beside the open one: reach, mass, payload, tool speed, and the range, speed and torque limit of each joint.

## 11. Save, report and export

- **Share**, **Projects** saves robots and poses with notes in one project file. Send that file to share all of it.
- **Share**, **Reports** makes a report in PDF or HTML with the robot, the pose, the settings and the results.
- **Share**, **Export** saves the DH table for a spreadsheet, scripts for the Robotics Toolbox in MATLAB and Python, a MuJoCo model, or the URDF.

If the app closes unexpectedly, it offers to restore the last robot and pose at the next start.

## 12. Settings and shortcuts

Settings has the number of decimals, radians or degrees, the dark or light theme, this manual, the tour and the check for a new version. The app goes online only for that check: when you press the button, or at each start if you tick the box.

| Keys | Action |
| --- | --- |
| Ctrl+K | Search for any screen or action |
| Ctrl+Z, Ctrl+Y | Undo, redo |
| F | Fit the robot in the view |
| Alt+1, Alt+2 and on | Go to a screen |

On a Mac, use Cmd in place of Ctrl.

## 13. When something goes wrong

| What you see | What to do |
| --- | --- |
| The robot has no shape, only lines | The mesh files are missing. Keep the robot's whole folder together and open the file again. |
| The file is rejected | Read the message: it names the mistake. Use **Repair and open** when it is offered. |
| Torque or payload is zero or unknown | The file has no masses or torque limits. Estimate the masses in Dynamics, or type the limits in Edit robot. |
| Inverse kinematics finds no answer | The point is out of reach or outside the joint limits. Try **any orientation**, or a point nearer the base. |
| The arm touches something it should not | Move the obstacle, or tick **Find a way round collisions** in Motion. |
| The first check of a large robot takes a while | Its shapes are being split up. This happens once each time you open it. |

Report a problem at <https://github.com/Abdelrahman-288/URDF2DT/issues>.

## 14. What the app does not do

- It does not control or connect to a real robot.
- Collision checks along a motion look at many moments, not at every one. Leave a safe distance.
- Simulation has no contact between links or with the floor.
- Results depend on the numbers in the robot file. Compare them with the maker's data sheet before you build or buy anything.
