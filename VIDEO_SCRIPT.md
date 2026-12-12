# Video script (under 2:50)

**0:00–0:15 — Problem.** An application can lose saved values when power disappears even if the filesystem is power-safe. QNX runs the application on the ECU, where application-level durability matters. Caption: “What survives a power cut?”

**0:15–1:25 — Live demo.** From the project directory, with QNX binaries in `~/qnx/bin` on the VM and SSH access configured for root:

```sh
mkdir -p workspace
ssh -p 2222 root@127.0.0.1 'mkdir -p /tmp/pc-bad /tmp/pc-good; ~/qnx/bin/odometer_bad /tmp/pc-bad /tmp/pc-bad.log; ~/qnx/bin/odometer_good /tmp/pc-good /tmp/pc-good.log'
scp -P 2222 root@127.0.0.1:/tmp/pc-bad.log workspace/pc-bad.log
scp -P 2222 root@127.0.0.1:/tmp/pc-good.log workspace/pc-good.log
python3 -m powercut check --log workspace/pc-bad.log --target odometer.csv --checker monotonic
python3 -m powercut check --log workspace/pc-good.log --target odometer.csv --checker monotonic
```

Show both reports. Caption: “In-place write vs durable update”.

**1:25–1:50 — Result and impact.** In the measured QNX 8.0 QEMU run, the bad app corrupted at crash point #1, with 0 of 3 values durable. The good app survived all 25 modeled crash states, with 3 of 3 values durable. The model helps find application persistence bugs before deployment. Caption: “Test crash states”.
