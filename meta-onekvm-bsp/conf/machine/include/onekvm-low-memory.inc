# Shared appliance policy, explicitly selected by constrained machines.
MACHINEOVERRIDES =. "onekvm-low-memory:"

# journald keeps its logs in RAM: 1/64 of the RAM, 4 MiB with 256 MiB.
# Machines with more RAM set a larger value.
ONEKVM_JOURNAL_RUNTIME_MB ??= "4"

# journald owns the logs; avoid keeping a second syslogd/klogd resident.
VIRTUAL-RUNTIME_base-utils-syslog = ""
