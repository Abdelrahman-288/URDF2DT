# URDF2DT compared with Pinocchio

Written by `scripts/compare_pinocchio.py` with Pinocchio 4.1.0: 308 robot files, 5 random poses each.

- Same result: **294 of 294** robots that both programs opened (largest difference below 1e-06).
- Pinocchio refused the file: 2
- not opened: 12

Differences are relative to the largest entry, or absolute when that is below 1. `—` means the file has no usable mass data.

| Quantity | Robots compared | Largest difference |
|---|---:|---:|
| pose | 294 | 3.1e-15 |
| jacobian | 294 | 5.4e-10 |
| gravity | 187 | 8.9e-12 |
| mass matrix | 187 | 2.2e-15 |

| Robot file | Free joints | Tool pose | Jacobian | Gravity | Mass matrix |
|---|---:|---:|---:|---:|---:|
| Atlas/urdf/atlas.urdf | 10 | 4e-16 | 5e-16 | 6e-16 | 4e-16 |
| C2 gripper/robotiq_c2_model.urdf | 1 | 4e-16 | 2e-16 | — | — |
| abb_crb15000_support/urdf/crb15000_5_95.urdf | 6 | 2e-16 | 2e-16 | — | — |
| abb_irb1200_support/urdf/irb1200_5_90.urdf | 6 | 2e-16 | 2e-16 | 5e-16 | 5e-16 |
| abb_irb1200_support/urdf/irb1200_7_70.urdf | 6 | 2e-16 | 2e-16 | — | — |
| abb_irb120_support/urdf/abbIrb120.urdf | 6 | 0e+00 | 2e-16 | 3e-16 | 4e-16 |
| abb_irb120_support/urdf/abbIrb120T.urdf | 6 | 0e+00 | 2e-16 | 3e-16 | 4e-16 |
| abb_irb120_support/urdf/irb120_3_58.urdf | 6 | 2e-16 | 2e-16 | 3e-16 | 4e-16 |
| abb_irb120_support/urdf/irb120t_3_58.urdf | 6 | 2e-16 | 2e-16 | 3e-16 | 4e-16 |
| abb_irb140/urdf/irb140.urdf | 6 | 8e-17 | 3e-16 | — | — |
| abb_irb140/urdf/irb140QT.urdf | 6 | 8e-17 | 3e-16 | — | — |
| abb_irb1600_support/urdf/abbIrb1600.urdf | 6 | 1e-16 | 2e-16 | — | — |
| abb_irb1600_support/urdf/irb1600_6_12.urdf | 6 | 2e-16 | 2e-16 | — | — |
| abb_irb1600_support/urdf/irb1600_8_145.urdf | 6 | 2e-16 | 2e-16 | — | — |
| abb_irb2400_support/urdf/irb2400.urdf | 6 | 2e-16 | 3e-16 | — | — |
| abb_irb2600_support/urdf/irb2600_12_165.urdf | 6 | 2e-16 | 2e-16 | — | — |
| abb_irb4400_support/urdf/irb4400l_30_243.urdf | 6 | 1e-16 | 4e-16 | — | — |
| abb_irb4600_support/urdf/irb4600_20_250.urdf | 6 | 2e-16 | 3e-16 | — | — |
| abb_irb4600_support/urdf/irb4600_40_255.urdf | 6 | 2e-16 | 3e-16 | — | — |
| abb_irb4600_support/urdf/irb4600_60_205.urdf | 6 | 2e-16 | 4e-16 | — | — |
| abb_irb52_support/urdf/irb52_7_120.urdf | 6 | 2e-16 | 2e-16 | — | — |
| abb_irb52_support/urdf/irb52_7_145.urdf | 6 | 2e-16 | 2e-16 | — | — |
| abb_irb5400_support/urdf/irb5400.urdf | 6 | 2e-16 | 9e-16 | — | — |
| abb_irb6600_support/urdf/irb6600_225_255.urdf | 6 | 1e-16 | 5e-16 | — | — |
| abb_irb6600_support/urdf/irb6640.urdf | 6 | 9e-17 | 3e-16 | — | — |
| abb_irb6640_support/urdf/irb6640_185_280.urdf | 6 | 3e-16 | 4e-16 | — | — |
| abb_irb6650s_support/urdf/irb6650s_125_350.urdf | 6 | 2e-16 | 5e-16 | — | — |
| abb_irb6650s_support/urdf/irb6650s_90_390.urdf | 6 | 2e-16 | 4e-16 | — | — |
| abb_irb6700_support/urdf/irb6700_200_260.urdf | 6 | 2e-16 | 3e-16 | — | — |
| abb_irb6700_support/urdf/irb6700_235_265.urdf | 6 | 2e-16 | 4e-16 | — | — |
| abb_irb7600_support/urdf/irb7600_150_350.urdf | 6 | 2e-16 | 5e-16 | — | — |
| al5d_description/urdf/al5d_robot.urdf | 4 | 1e-15 | 5e-10 | 4e-16 | 8e-18 |
| allegro_hand_description/urdf/allegro_hand_description_left.urdf | 4 | 0e+00 | 6e-17 | 7e-18 | 1e-19 |
| allegro_hand_description/urdf/allegro_hand_description_right.urdf | 4 | 6e-17 | 6e-17 | 7e-18 | 3e-19 |
| amr_robots_description/urdf/amrPioneer3AT.urdf | 1 | 0e+00 | 0e+00 | 0e+00 | 0e+00 |
| amr_robots_description/urdf/amrPioneer3DX.urdf | 2 | 0e+00 | 6e-17 | 3e-18 | 1e-17 |
| amr_robots_description/urdf/amrPioneerLX.urdf | 1 | 0e+00 | 0e+00 | 0e+00 | 0e+00 |
| anymal/anymal.urdf | 3 | 1e-16 | 1e-16 | 3e-16 | 6e-17 |
| anymal_b_simple_description/urdf/anymal.urdf | 3 | 1e-16 | 1e-16 | 3e-16 | 6e-17 |
| baxter_description/urdf/baxter.urdf | 7 | 3e-16 | 4e-16 | 8e-16 | 7e-16 |
| baxter_description/urdf/rethinkBaxter.urdf | 7 | 3e-16 | 4e-16 | 8e-16 | 7e-16 |
| curated/branched_robot/branched_robot.urdf | 2 | 0e+00 | 3e-17 | — | — |
| curated/scara/scara_rrpr.urdf | 4 | 1e-16 | 2e-16 | — | — |
| curated/serial_arm/serial_arm.urdf | 3 | 0e+00 | 6e-17 | — | — |
| description/urdf/pioneer-lx-devil.urdf | 6 | 2e-16 | 2e-13 | — | — |
| description/urdf/pioneer-lx.urdf | 1 | 0e+00 | 0e+00 | 0e+00 | 0e+00 |
| description/urdf/pioneer3at.urdf | 1 | 0e+00 | 0e+00 | 0e+00 | 0e+00 |
| description/urdf/pioneer3dx.urdf | 2 | 0e+00 | 6e-17 | 3e-18 | 1e-17 |
| dual panda/dual_panda.urdf | 7 | 5e-16 | 4e-16 | — | — |
| examples/mixed_joints.urdf | 3 | 0e+00 | 1e-16 | — | — |
| fanuc_cr35ia_support/urdf/cr35ia.urdf | 6 | 2e-16 | 4e-16 | — | — |
| fanuc_cr7ia_support/urdf/cr7ia.urdf | 6 | 2e-16 | 2e-16 | — | — |
| fanuc_cr7ia_support/urdf/cr7ial.urdf | 6 | 2e-16 | 3e-16 | — | — |
| fanuc_crx10ia_support/urdf/crx10ial.urdf | 6 | 2e-16 | 2e-16 | — | — |
| fanuc_lrmate200i_support/urdf/lrmate200i.urdf | 6 | 2e-16 | 2e-16 | — | — |
| fanuc_lrmate200ib_support/urdf/fanucLRMate200ib.urdf | 6 | 1e-16 | 3e-16 | — | — |
| fanuc_lrmate200ib_support/urdf/lrmate200ib.urdf | 6 | 2e-16 | 3e-16 | — | — |
| fanuc_lrmate200ib_support/urdf/lrmate200ib3l.urdf | 6 | 2e-16 | 2e-16 | — | — |
| fanuc_lrmate200ic_support/urdf/lrmate200ic.urdf | 6 | 2e-16 | 2e-16 | — | — |
| fanuc_lrmate200ic_support/urdf/lrmate200ic5f.urdf | 5 | 3e-16 | 4e-16 | — | — |
| fanuc_lrmate200ic_support/urdf/lrmate200ic5h.urdf | 5 | 3e-16 | 4e-16 | — | — |
| fanuc_lrmate200ic_support/urdf/lrmate200ic5hs.urdf | 5 | 3e-16 | 4e-16 | — | — |
| fanuc_lrmate200ic_support/urdf/lrmate200ic5l.urdf | 6 | 2e-16 | 3e-16 | — | — |
| fanuc_lrmate200id_support/urdf/lrmate200id.urdf | 6 | 2e-16 | 3e-16 | — | — |
| fanuc_lrmate200id_support/urdf/lrmate200id4s.urdf | 6 | 2e-16 | 2e-16 | — | — |
| fanuc_lrmate200id_support/urdf/lrmate200id4sc.urdf | 6 | 2e-16 | 2e-16 | — | — |
| fanuc_lrmate200id_support/urdf/lrmate200id4sh.urdf | 5 | 3e-16 | 4e-16 | — | — |
| fanuc_lrmate200id_support/urdf/lrmate200id7h.urdf | 5 | 2e-16 | 3e-16 | — | — |
| fanuc_lrmate200id_support/urdf/lrmate200id7l.urdf | 6 | 2e-16 | 3e-16 | — | — |
| fanuc_lrmate200id_support/urdf/lrmate200id7lc.urdf | 6 | 2e-16 | 3e-16 | — | — |
| fanuc_m10ia_support/urdf/m10ia.urdf | 6 | 2e-16 | 3e-16 | — | — |
| fanuc_m10ia_support/urdf/m10ia7l.urdf | 6 | 2e-16 | 3e-16 | — | — |
| fanuc_m16ib_support/urdf/fanucM16ib.urdf | 6 | 8e-17 | 4e-16 | — | — |
| fanuc_m16ib_support/urdf/m16ib20.urdf | 6 | 2e-16 | 4e-16 | — | — |
| fanuc_m20ia_support/urdf/m20ia.urdf | 6 | 2e-16 | 4e-16 | — | — |
| fanuc_m20ia_support/urdf/m20ia10l.urdf | 6 | 2e-16 | 3e-16 | — | — |
| fanuc_m20ib_support/urdf/m20ib25.urdf | 6 | 2e-16 | 3e-16 | — | — |
| fanuc_m430ia_support/urdf/m430ia2f.urdf | 5 | 1e-16 | 3e-16 | — | — |
| fanuc_m430ia_support/urdf/m430ia2p.urdf | 6 | 2e-16 | 3e-16 | — | — |
| fanuc_m6ib_support/urdf/m6ib.urdf | 6 | 1e-16 | 4e-16 | — | — |
| fanuc_m6ib_support/urdf/m6ib6s.urdf | 6 | 2e-16 | 2e-16 | — | — |
| fanuc_m710ic_support/urdf/m710ic45m.urdf | 6 | 2e-16 | 2e-16 | — | — |
| fanuc_m710ic_support/urdf/m710ic50.urdf | 6 | 2e-16 | 4e-16 | — | — |
| fanuc_m900ia_support/urdf/m900ia260l.urdf | 6 | 2e-16 | 6e-16 | — | — |
| fanuc_m900ib_support/urdf/m900ib700.urdf | 6 | 2e-16 | 3e-16 | — | — |
| fanuc_r1000ia_support/urdf/r1000ia80f.urdf | 6 | 1e-16 | 4e-16 | — | — |
| fanuc_r2000ib_support/urdf/r2000ib210f.urdf | 6 | 2e-16 | 3e-16 | — | — |
| fanuc_r2000ic_support/urdf/r2000ic125l.urdf | 6 | 2e-16 | 5e-16 | — | — |
| fanuc_r2000ic_support/urdf/r2000ic165f.urdf | 6 | 2e-16 | 4e-16 | — | — |
| fanuc_r2000ic_support/urdf/r2000ic210f.urdf | 6 | 2e-16 | 4e-16 | — | — |
| fanuc_r2000ic_support/urdf/r2000ic210l.urdf | 6 | 2e-16 | 5e-16 | — | — |
| fanuc_r2000ic_support/urdf/r2000ic270f.urdf | 6 | 2e-16 | 4e-16 | — | — |
| fetch/robots/fetch.urdf | 1 | 0e+00 | 0e+00 | 1e-16 | 0e+00 |
| fetch_description/robots/fetch.urdf | 3 | 2e-22 | 1e-16 | 3e-16 | 6e-16 |
| fetch_description/robots/fetch_camera.urdf | 5 | 0e+00 | 1e-16 | 9e-12 | 4e-16 |
| fetch_description/robots/freight.urdf | 1 | 0e+00 | 2e-18 | 0e+00 | 0e+00 |
| franka_description/robots/dual_panda/dual_panda.urdf | 7 | 5e-16 | 4e-16 | — | — |
| franka_description/robots/fr3/fr3.urdf | 7 | 4e-16 | 4e-16 | — | — |
| franka_description/robots/frankaEmikaPanda.urdf | 8 | 3e-16 | 3e-16 | — | — |
| franka_description/robots/panda/panda.urdf | 7 | 6e-16 | 3e-16 | — | — |
| franka_panda/panda.urdf | 7 | 4e-16 | 3e-16 | 8e-16 | 1e-15 |
| ginger_robot/gingerurdf.urdf | 14 | 2e-15 | 4e-11 | 6e-16 | 1e-15 |
| iiwa_description/urdf/dual_iiwa14_polytope_collision.urdf | 7 | 2e-16 | 5e-16 | 4e-16 | 6e-16 |
| iiwa_description/urdf/iiwa14_no_collision.urdf | 7 | 3e-16 | 3e-16 | 2e-16 | 4e-16 |
| iiwa_description/urdf/iiwa14_polytope_collision.urdf | 7 | 3e-16 | 3e-16 | 2e-16 | 4e-16 |
| iiwa_description/urdf/iiwa14_primitive_collision.urdf | 7 | 3e-16 | 3e-16 | 2e-16 | 4e-16 |
| iiwa_description/urdf/iiwa14_spheres_collision.urdf | 7 | 3e-16 | 3e-16 | 2e-16 | 4e-16 |
| iiwa_description/urdf/iiwa14_spheres_dense_collision.urdf | 7 | 3e-16 | 3e-16 | 2e-16 | 4e-16 |
| iiwa_description/urdf/iiwa14_spheres_dense_elbow_collision.urdf | 7 | 3e-16 | 3e-16 | 2e-16 | 4e-16 |
| iiwa_description/urdf/kukaIiwa14.urdf | 7 | 3e-16 | 3e-16 | 4e-16 | 8e-16 |
| iiwa_description/urdf/kukaIiwa7.urdf | 7 | 3e-16 | 3e-16 | 5e-16 | 4e-16 |
| iiwa_description/urdf/planar_iiwa14_spheres_dense_elbow_collision.urdf | 3 | 4e-16 | 9e-16 | 7e-16 | 2e-16 |
| jackal_description/urdf/clearpathJackal.urdf | 1 | 0e+00 | 0e+00 | 0e+00 | 0e+00 |
| jackal_description/urdf/jackal.urdf | 1 | 0e+00 | 0e+00 | 0e+00 | 0e+00 |
| juandpenan/onrobot_2fg7_description/urdf/onrobot_2fg7_upload.urdf | 1 | 0e+00 | 0e+00 | 0e+00 | 0e+00 |
| kinova/kinova.urdf | 6 | 4e-16 | 5e-16 | 8e-16 | 8e-16 |
| kinova_description/urdf/j2n4s300_standalone.urdf | 4 | 3e-16 | 3e-16 | 3e-16 | 2e-16 |
| kinova_description/urdf/j2n6s200_standalone.urdf | 6 | 3e-16 | 3e-16 | 4e-16 | 4e-16 |
| kinova_description/urdf/j2n6s300_standalone.urdf | 6 | 3e-16 | 3e-16 | 6e-16 | 6e-16 |
| kinova_description/urdf/j2n7s300_standalone.urdf | 7 | 5e-16 | 6e-16 | 5e-16 | 8e-16 |
| kinova_description/urdf/j2s6s200_standalone.urdf | 6 | 3e-16 | 4e-16 | 3e-16 | 4e-16 |
| kinova_description/urdf/j2s6s300_standalone.urdf | 6 | 3e-16 | 4e-16 | 3e-16 | 4e-16 |
| kinova_description/urdf/j2s7s300_standalone.urdf | 7 | 7e-16 | 6e-16 | 6e-16 | 8e-16 |
| kinova_description/urdf/kinovaJacoJ2N6S200.urdf | 6 | 4e-16 | 6e-16 | 6e-16 | 3e-16 |
| kinova_description/urdf/kinovaJacoJ2N6S300.urdf | 6 | 4e-16 | 6e-16 | 7e-16 | 2e-16 |
| kinova_description/urdf/kinovaJacoJ2N7S300.urdf | 7 | 4e-16 | 3e-16 | 6e-16 | 4e-16 |
| kinova_description/urdf/kinovaJacoJ2S6S300.urdf | 6 | 4e-16 | 5e-16 | 8e-16 | 6e-16 |
| kinova_description/urdf/kinovaJacoJ2S7S300.urdf | 7 | 3e-16 | 4e-16 | 5e-16 | 6e-16 |
| kinova_description/urdf/kinovaJacoTwoArmExample.urdf | 6 | 6e-16 | 5e-16 | 5e-16 | 2e-16 |
| kinova_description/urdf/kinovaMicoM1N4S200.urdf | 4 | 2e-16 | 3e-16 | 4e-16 | 2e-16 |
| kinova_description/urdf/kinovaMicoM1N6S200.urdf | 6 | 3e-16 | 4e-16 | 4e-16 | 1e-16 |
| kinova_description/urdf/kinovaMicoM1N6S300.urdf | 6 | 3e-16 | 4e-16 | 6e-16 | 2e-16 |
| kinova_description/urdf/m1n4s200_standalone.urdf | 4 | 3e-16 | 6e-16 | 3e-16 | 7e-17 |
| kinova_description/urdf/m1n6s200_standalone.urdf | 6 | 4e-16 | 4e-16 | 4e-16 | 2e-16 |
| kinova_description/urdf/m1n6s300_standalone.urdf | 6 | 4e-16 | 4e-16 | 8e-16 | 1e-16 |
| kinova_description/urdf/two_arm_robot_example_standalone.urdf | 6 | 4e-16 | 3e-16 | 5e-16 | 3e-16 |
| kortex_description/urdf/kinovaGen3.urdf | 7 | 2e-15 | 2e-15 | 2e-15 | 6e-16 |
| kortex_v12_description/robots/kinovaGen3V12.urdf | 7 | 2e-15 | 2e-15 | 2e-15 | 2e-15 |
| kuka_description/kuka_lbr_iiwa/urdf/lbr_iiwa_14_r820.urdf | 7 | 1e-16 | 2e-16 | — | — |
| kuka_iiwa/model.urdf | 7 | 3e-16 | 3e-16 | 4e-16 | 8e-16 |
| kuka_kr10_support/urdf/kr10r1100sixx.urdf | 6 | 3e-16 | 3e-16 | — | — |
| kuka_kr10_support/urdf/kr10r1420.urdf | 6 | 3e-16 | 2e-16 | — | — |
| kuka_kr10_support/urdf/kr10r900_2.urdf | 6 | 3e-16 | 2e-16 | — | — |
| kuka_kr120_support/urdf/kr120r2500pro.urdf | 6 | 1e-16 | 2e-16 | 4e-16 | 5e-16 |
| kuka_kr150_support/urdf/kr150_2.urdf | 6 | 2e-16 | 3e-16 | — | — |
| kuka_kr150_support/urdf/kr150r3100_2.urdf | 6 | 2e-16 | 2e-16 | — | — |
| kuka_kr16_support/urdf/kr16_2.urdf | 6 | 1e-16 | 2e-16 | 2e-16 | 6e-16 |
| kuka_kr210_support/urdf/kr210l150.urdf | 6 | 3e-16 | 6e-16 | 8e-16 | 4e-16 |
| kuka_kr3_support/urdf/kr3r540.urdf | 6 | 2e-16 | 2e-16 | — | — |
| kuka_kr5_support/urdf/kr5_arc.urdf | 6 | 6e-16 | 3e-16 | 4e-16 | 5e-16 |
| kuka_kr6_support/urdf/kr6r700sixx.urdf | 6 | 3e-16 | 2e-16 | — | — |
| kuka_kr6_support/urdf/kr6r900_2.urdf | 6 | 3e-16 | 2e-16 | — | — |
| kuka_kr6_support/urdf/kr6r900sixx.urdf | 6 | 3e-16 | 2e-16 | — | — |
| kuka_lbr_iiwa_support/urdf/lbr_iiwa_14_r820.urdf | 7 | 1e-16 | 2e-16 | — | — |
| mecademic_description/urdf/meca500r3.urdf | 6 | 0e+00 | 3e-16 | — | — |
| mir_description/urdf/mir.urdf | 2 | 0e+00 | 6e-17 | 0e+00 | 2e-18 |
| motoman_mh5_support/urdf/mh5.urdf | 6 | 1e-16 | 3e-16 | — | — |
| motoman_mh5_support/urdf/yaskawaMotomanMH5.urdf | 6 | 1e-16 | 4e-16 | — | — |
| motoman_sia10d_support/urdf/sia10d.urdf | 7 | 0e+00 | 2e-16 | 6e-16 | 3e-16 |
| motoman_sia10f_support/urdf/sia10f.urdf | 7 | 0e+00 | 2e-16 | — | — |
| motoman_sia20d_support/urdf/sia20d.urdf | 7 | 2e-16 | 3e-16 | — | — |
| motoman_sia5d_support/urdf/sia5d.urdf | 7 | 3e-16 | 2e-16 | — | — |
| movo_description/urdf/kinovaMovo.urdf | 9 | 2e-15 | 2e-15 | 6e-16 | 2e-16 |
| open_manipulator_description/urdf/open_manipulator.urdf | 5 | 1e-17 | 6e-17 | 2e-16 | 6e-18 |
| open_manipulator_description/urdf/open_manipulator_robot.urdf | 5 | 1e-17 | 6e-17 | 2e-16 | 6e-18 |
| open_manipulator_description/urdf/robotisOpenManipulator.urdf | 5 | 3e-17 | 6e-17 | 1e-16 | 7e-18 |
| osaka_university_onrobot/onrobot_rg2_visualization/urdf/onrobot_rg2_model.urdf | 1 | 0e+00 | 1e-16 | 3e-18 | 4e-19 |
| osaka_university_onrobot/onrobot_rg6_visualization/urdf/onrobot_rg6_model.urdf | 1 | 3e-17 | 1e-16 | 3e-18 | 4e-19 |
| panda/panda_serial.urdf | 7 | 3e-16 | 3e-16 | 6e-16 | 8e-16 |
| pr2/pr2.urdf | 8 | 1e-16 | 3e-16 | 9e-18 | 1e-17 |
| pr2_description/robots/willowgaragePR2.urdf | 10 | 2e-16 | 4e-16 | 2e-16 | 2e-17 |
| puma560_description/urdf/puma560_robot.urdf | 6 | 1e-15 | 9e-16 | — | — |
| pxpincher/urdf/pincher_arm.urdf | 5 | 6e-16 | 3e-16 | 8e-17 | 3e-18 |
| pxpincher/urdf/turtlebot_arm.urdf | 5 | 6e-16 | 3e-16 | 8e-17 | 3e-18 |
| qarm_description/urdf/QARM.urdf | 4 | 4e-16 | 4e-16 | 3e-16 | 7e-17 |
| qarm_description/urdf/quanserQArm.urdf | 4 | 4e-16 | 4e-16 | 3e-16 | 7e-17 |
| quanser_description/urdf/quanserQBot2e.urdf | 1 | 0e+00 | 0e+00 | 0e+00 | 0e+00 |
| quanser_description/urdf/quanserQCar.urdf | 2 | 2e-16 | 1e-16 | 0e+00 | 4e-19 |
| r2_description/robots/r2_left_forearm.urdf | 5 | 8e-16 | 7e-16 | 2e-18 | 3e-18 |
| r2_description/robots/r2b.urdf | 12 | 3e-15 | 2e-15 | 2e-15 | 2e-15 |
| r2_description/robots/r2b_control.urdf | 11 | 3e-15 | 2e-15 | 2e-15 | 1e-15 |
| r2_description/robots/r2b_dynamics.urdf | 8 | 3e-15 | 3e-15 | 2e-15 | 2e-15 |
| r2_description/robots/r2b_sim_upperbody_control.urdf.urdf | 11 | 3e-15 | 2e-15 | 2e-15 | 1e-15 |
| r2_description/robots/r2b_sim_upperbody_dynamics.urdf.urdf | 8 | 3e-15 | 3e-15 | 2e-15 | 2e-15 |
| r2_description/robots/r2c1.urdf | 12 | 3e-15 | 2e-15 | 2e-15 | 2e-15 |
| r2_description/robots/r2c1_control.urdf | 11 | 3e-15 | 2e-15 | 2e-15 | 1e-15 |
| r2_description/robots/r2c1_dynamics.urdf | 8 | 3e-15 | 3e-15 | 2e-15 | 2e-15 |
| r2_description/robots/r2c5.urdf | 12 | 3e-15 | 3e-15 | 2e-15 | 2e-15 |
| r2_description/robots/r2c5_control.urdf | 11 | 3e-15 | 2e-15 | 2e-15 | 1e-15 |
| r2_description/robots/r2c5_dynamics.urdf | 8 | 3e-15 | 3e-15 | 2e-15 | 2e-15 |
| r2_description/robots/r2c6.urdf | 12 | 3e-15 | 2e-15 | 2e-15 | 2e-15 |
| r2_description/robots/r2c6_control.urdf | 11 | 3e-15 | 2e-15 | 2e-15 | 1e-15 |
| r2_description/robots/r2c6_dynamics.urdf | 8 | 3e-15 | 3e-15 | 2e-15 | 2e-15 |
| r2_description/robots/r2c6_valve.urdf | 12 | 3e-15 | 2e-15 | 2e-15 | 2e-15 |
| r2_description/robots/r2c_sim_full_control.urdf.urdf | 11 | 3e-15 | 2e-15 | 2e-15 | 1e-15 |
| r2_description/robots/r2c_sim_full_dynamics.urdf.urdf | 8 | 3e-15 | 3e-15 | 2e-15 | 2e-15 |
| r2_description/robots/r2c_sim_legs_control.urdf.urdf | 7 | 1e-15 | 7e-16 | 7e-16 | 9e-16 |
| r2_description/robots/r2c_sim_legs_dynamics.urdf.urdf | 7 | 1e-15 | 7e-16 | 7e-16 | 9e-16 |
| r2_description/robots/r2c_sim_upperbody_control.urdf.urdf | 11 | 3e-15 | 2e-15 | 2e-15 | 1e-15 |
| r2_description/robots/r2c_sim_upperbody_dynamics.urdf.urdf | 8 | 3e-15 | 3e-15 | 2e-15 | 2e-15 |
| rethink_ee_description/urdf/electric_gripper/rethink_electric_gripper.urdf | 1 | 0e+00 | 0e+00 | 0e+00 | 0e+00 |
| robotiq2F85/urdf/robotiq2F85.urdf | 1 | 3e-17 | 3e-17 | 1e-17 | 8e-20 |
| robotiq_2f_140_gripper_visualization/urdf/robotiq_arg2f_140_model.urdf | 1 | 2e-16 | 1e-16 | 7e-18 | 1e-19 |
| robotiq_2f_85_gripper_visualization/urdf/robotiq_arg2f_85_model.urdf | 1 | 3e-17 | 3e-17 | — | — |
| robotiq_2f_c2_gripper_visualization/urdf/robotiq_c2_model.urdf | 1 | 4e-16 | 2e-16 | — | — |
| robotiq_3f_gripper_visualization/cfg/robotiq-3f-gripper_articulated.urdf | 4 | 6e-16 | 2e-16 | 6e-17 | 5e-18 |
| sawyer_description/urdf/rethinkSawyer.urdf | 7 | 6e-16 | 4e-16 | 4e-16 | 5e-16 |
| scara/scara_rrpr.urdf | 4 | 1e-16 | 2e-16 | — | — |
| schunk_lwa4p/robot.urdf | 7 | 2e-15 | 2e-15 | 4e-15 | 8e-16 |
| schunk_modular_robotics/schunk_description/urdf/schunk_lwa4d.urdf | 7 | 7e-16 | 8e-16 | 6e-17 | 7e-18 |
| schunk_modular_robotics/schunk_description/urdf/schunk_lwa4p.urdf | 6 | 2e-15 | 1e-15 | 4e-16 | 1e-17 |
| schunk_modular_robotics/schunk_description/urdf/schunk_lwa4p_extended.urdf | 7 | 5e-16 | 4e-16 | 8e-17 | 7e-18 |
| schunk_modular_robotics/schunk_description/urdf/schunk_pg70.urdf | 1 | 0e+00 | 0e+00 | 0e+00 | 0e+00 |
| schunk_modular_robotics/schunk_description/urdf/schunk_pw70.urdf | 2 | 0e+00 | 1e-16 | 2e-18 | 3e-18 |
| spot_base_urdf/model.urdf | 3 | 1e-16 | 1e-16 | — | — |
| spot_ros/spot_description/urdf/spot.urdf | 3 | 1e-16 | 1e-16 | — | — |
| spot_ros/spot_description/urdf/spot_arm.urdf | 7 | 2e-16 | 4e-16 | 5e-16 | 4e-16 |
| staubli_rx160_support/urdf/rx160.urdf | 6 | 2e-16 | 3e-16 | 3e-16 | 2e-16 |
| staubli_rx160_support/urdf/rx160l.urdf | 6 | 2e-16 | 5e-16 | 4e-16 | 6e-16 |
| staubli_tx2_60_support/urdf/tx2_60.urdf | 6 | 2e-16 | 4e-16 | — | — |
| staubli_tx2_60_support/urdf/tx2_60l.urdf | 6 | 2e-16 | 4e-16 | — | — |
| staubli_tx2_90_support/urdf/tx2_90.urdf | 6 | 1e-16 | 5e-16 | — | — |
| staubli_tx2_90_support/urdf/tx2_90l.urdf | 6 | 1e-16 | 5e-16 | — | — |
| staubli_tx2_90_support/urdf/tx2_90xl.urdf | 6 | 1e-16 | 5e-16 | — | — |
| staubli_tx60_support/urdf/tx60.urdf | 6 | 0e+00 | 2e-16 | 7e-16 | 4e-16 |
| staubli_tx60_support/urdf/tx60l.urdf | 6 | 2e-16 | 4e-16 | 5e-16 | 5e-16 |
| staubli_tx90_support/urdf/tx90.urdf | 6 | 1e-16 | 5e-16 | 3e-16 | 7e-16 |
| staubli_tx90_support/urdf/tx90l.urdf | 6 | 1e-16 | 5e-16 | 3e-16 | 4e-16 |
| staubli_tx90_support/urdf/tx90xl.urdf | 6 | 1e-16 | 5e-16 | 5e-16 | 6e-16 |
| turtlebot3_description/urdf/robotisTurtleBot3Burger.urdf | 1 | 2e-16 | 1e-16 | 0e+00 | 7e-21 |
| turtlebot3_description/urdf/robotisTurtleBot3Waffle.urdf | 1 | 2e-16 | 1e-16 | 0e+00 | 7e-21 |
| turtlebot3_description/urdf/robotisTurtleBot3WaffleForOpenManipulator.urdf | 1 | 2e-16 | 1e-16 | 0e+00 | 7e-21 |
| turtlebot3_description/urdf/robotisTurtleBot3WafflePi.urdf | 1 | 2e-16 | 1e-16 | 0e+00 | 7e-21 |
| turtlebot3_description/urdf/robotisTurtleBot3WafflePiForOpenManipulator.urdf | 1 | 2e-16 | 1e-16 | 0e+00 | 7e-21 |
| turtlebot3_description/urdf/turtlebot3_burger.urdf | 1 | 2e-16 | 1e-16 | 0e+00 | 7e-21 |
| turtlebot3_description/urdf/turtlebot3_burger_for_autorace.urdf | 1 | 2e-16 | 1e-16 | 0e+00 | 7e-21 |
| turtlebot3_description/urdf/turtlebot3_burger_for_autorace_2020.urdf | 1 | 1e-16 | 2e-17 | 0e+00 | 4e-19 |
| turtlebot3_description/urdf/turtlebot3_waffle.urdf | 1 | 2e-16 | 1e-16 | 0e+00 | 7e-21 |
| turtlebot3_description/urdf/turtlebot3_waffle_for_open_manipulator.urdf | 1 | 2e-16 | 1e-16 | 0e+00 | 7e-21 |
| turtlebot3_description/urdf/turtlebot3_waffle_pi.urdf | 1 | 2e-16 | 1e-16 | 0e+00 | 7e-21 |
| turtlebot3_description/urdf/turtlebot3_waffle_pi_for_open_manipulator.urdf | 1 | 2e-16 | 1e-16 | 0e+00 | 7e-21 |
| ur10/ur10_robot.urdf | 6 | 2e-16 | 5e-16 | 4e-16 | 4e-16 |
| ur5/ur5_gripper.urdf | 6 | 2e-16 | 3e-16 | 5e-16 | 4e-16 |
| ur5/ur5_serial.urdf | 6 | 2e-16 | 3e-16 | 8e-16 | 4e-16 |
| ur5/ur5_upstream.urdf | 6 | 2e-16 | 3e-16 | 4e-16 | 3e-16 |
| ur_description/urdf/universalUR10.urdf | 6 | 2e-16 | 5e-16 | 4e-16 | 4e-16 |
| ur_description/urdf/universalUR3.urdf | 6 | 2e-16 | 3e-16 | 6e-16 | 4e-16 |
| ur_description/urdf/universalUR5.urdf | 6 | 2e-16 | 3e-16 | 4e-16 | 3e-16 |
| ur_description/urdf/ur10.urdf | 6 | 3e-16 | 2e-16 | 4e-16 | 3e-16 |
| ur_description/urdf/ur10e.urdf | 6 | 3e-16 | 2e-16 | 3e-16 | 3e-16 |
| ur_description/urdf/ur16e.urdf | 6 | 3e-16 | 2e-16 | 6e-16 | 8e-16 |
| ur_description/urdf/ur3.urdf | 6 | 3e-16 | 2e-16 | 4e-16 | 4e-16 |
| ur_description/urdf/ur3e.urdf | 6 | 3e-16 | 2e-16 | 5e-16 | 1e-16 |
| ur_description/urdf/ur5.urdf | 6 | 3e-16 | 2e-16 | 4e-16 | 6e-16 |
| ur_description/urdf/ur5e.urdf | 6 | 3e-16 | 2e-16 | 3e-16 | 4e-16 |
| ur_e_description/urdf/universalUR10e.urdf | 6 | 3e-16 | 2e-16 | 2e-16 | 6e-16 |
| ur_e_description/urdf/universalUR16e.urdf | 6 | 3e-16 | 2e-16 | 4e-16 | 8e-16 |
| ur_e_description/urdf/universalUR3e.urdf | 6 | 3e-16 | 2e-16 | 4e-16 | 3e-16 |
| ur_e_description/urdf/universalUR5e.urdf | 6 | 3e-16 | 2e-16 | 5e-16 | 3e-16 |
| val_description/model/robots/forearm_left.urdf | 6 | 2e-16 | 2e-16 | 1e-16 | 5e-18 |
| val_description/model/robots/forearm_right.urdf | 6 | 2e-16 | 2e-16 | 1e-16 | 5e-18 |
| val_description/model/robots/valkyrie_A.urdf | 13 | 2e-16 | 4e-16 | 2e-16 | 4e-16 |
| val_description/model/robots/valkyrie_A_arm_mass_sims.urdf | 7 | 0e+00 | 2e-16 | 5e-16 | 3e-16 |
| val_description/model/robots/valkyrie_B.urdf | 13 | 2e-16 | 4e-16 | 2e-16 | 4e-16 |
| val_description/model/robots/valkyrie_B_arm_mass_sims.urdf | 7 | 0e+00 | 2e-16 | 5e-16 | 3e-16 |
| val_description/model/robots/valkyrie_C.urdf | 13 | 2e-16 | 4e-16 | 2e-16 | 4e-16 |
| val_description/model/robots/valkyrie_C_arm_mass_sims.urdf | 7 | 0e+00 | 2e-16 | 5e-16 | 3e-16 |
| val_description/model/robots/valkyrie_D.urdf | 13 | 2e-16 | 4e-16 | 2e-16 | 4e-16 |
| val_description/model/robots/valkyrie_D_arm_mass_sims.urdf | 7 | 0e+00 | 2e-16 | 5e-16 | 3e-16 |
| val_description/model/robots/valkyrie_sim.urdf | 13 | 2e-16 | 4e-16 | 2e-16 | 4e-16 |
| val_description/model/robots/valkyrie_sim_angled_legj1s.urdf | 13 | 2e-16 | 3e-16 | 2e-16 | 2e-16 |
| val_description/model/robots/valkyrie_sim_arm_mass_sims.urdf | 7 | 0e+00 | 2e-16 | 5e-16 | 3e-16 |
| val_description/model/robots/valkyrie_sim_gazebo_sync.urdf | 13 | 2e-16 | 4e-16 | 2e-16 | 4e-16 |
| valkyrie/urdf/urdf/valkyrie.urdf | 10 | 1e-16 | 3e-16 | 3e-16 | 4e-16 |
| xacro_generated/franka_description/robots/frankie.urdf | 10 | 2e-16 | 3e-16 | — | — |
| xacro_generated/franka_description/robots/panda.urdf | 8 | 7e-16 | 6e-16 | — | — |
| xacro_generated/interbotix_descriptions/urdf/px100.urdf | 5 | 2e-16 | 4e-16 | 6e-17 | 3e-18 |
| xacro_generated/interbotix_descriptions/urdf/px150.urdf | 6 | 2e-16 | 4e-16 | 5e-16 | 1e-17 |
| xacro_generated/interbotix_descriptions/urdf/rx150.urdf | 6 | 2e-16 | 2e-16 | 2e-16 | 7e-18 |
| xacro_generated/interbotix_descriptions/urdf/rx200.urdf | 6 | 2e-16 | 2e-16 | 1e-16 | 2e-17 |
| xacro_generated/interbotix_descriptions/urdf/vx300.urdf | 6 | 1e-16 | 4e-16 | 4e-16 | 1e-16 |
| xacro_generated/interbotix_descriptions/urdf/vx300s.urdf | 7 | 2e-16 | 4e-16 | 2e-16 | 1e-16 |
| xacro_generated/interbotix_descriptions/urdf/wx200.urdf | 6 | 2e-16 | 4e-16 | 3e-16 | 3e-17 |
| xacro_generated/interbotix_descriptions/urdf/wx250.urdf | 6 | 2e-16 | 3e-16 | 2e-16 | 4e-17 |
| xacro_generated/interbotix_descriptions/urdf/wx250s.urdf | 7 | 2e-16 | 4e-16 | 2e-16 | 6e-17 |
| xacro_generated/kinova_description/urdf/j2n4s300.urdf | 4 | 3e-16 | 3e-16 | 3e-16 | 2e-16 |
| xacro_generated/kinova_description/urdf/kinovaGen3.urdf | 7 | 2e-15 | 2e-15 | 2e-15 | 2e-15 |
| xacro_generated/pr2_description/robots/pr2.urdf | 10 | 2e-16 | 2e-16 | 2e-16 | 2e-17 |
| xacro_generated/ur_description/urdf/ur10.urdf | 6 | 6e-16 | 4e-16 | 3e-15 | 6e-16 |
| xacro_generated/ur_description/urdf/ur3.urdf | 6 | 6e-16 | 5e-16 | 2e-15 | 2e-16 |
| xacro_generated/ur_description/urdf/ur5.urdf | 6 | 6e-16 | 4e-16 | 2e-15 | 4e-16 |
| yumi/yumi.urdf | 8 | 7e-16 | 7e-16 | 7e-16 | 9e-16 |
| yumi_description/urdf/abbYuMi.urdf | 8 | 7e-16 | 7e-16 | 7e-16 | 9e-16 |
| yumi_description/urdf/yumi.urdf | 8 | 7e-16 | 7e-16 | 7e-16 | 9e-16 |

## Not compared

| Robot file | Why |
|---|---|
| eve_r3_description/urdf/eve_r3.urdf | Pinocchio refused the file: The XML stream does not contain a valid URDF model. |
| halodi/eve_r3.urdf | Pinocchio refused the file: The XML stream does not contain a valid URDF model. |
| husky_description/urdf/clearpathHusky.urdf | not opened |
| osaka_university_onrobot/onrobot_vg10_visualization/urdf/onrobot_vg10_model.urdf | not opened |
| osaka_university_onrobot/onrobot_vgc10_visualization/urdf/onrobot_vgc10_1cup_model.urdf | not opened |
| osaka_university_onrobot/onrobot_vgc10_visualization/urdf/onrobot_vgc10_4cups_model.urdf | not opened |
| r2_description/robots/r2_left_gripper.urdf | not opened |
| rethink_ee_description/urdf/pneumatic_gripper/rethink_pneumatic_gripper.urdf | not opened |
| robotiq_3f_gripper_visualization/cfg/robotiq-3f-gripper_mesh.urdf | not opened |
| robotiq_ft_sensor/urdf/example_use_robotiq_ft300.urdf | not opened |
| robotis_op_description/robots/robotisOP2.urdf | not opened |
| turtlebot_description/robots/clearpathTurtleBot2.urdf | not opened |
| val_description/model/robots/imu_test.urdf | not opened |
| val_description/model/robots/test_bench.urdf | not opened |
