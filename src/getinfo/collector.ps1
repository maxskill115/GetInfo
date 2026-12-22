# GetInfo hardware collector (Windows PowerShell 5.1+ / PowerShell 7+)
# Outputs a single JSON document on stdout. All labels are ASCII so the file
# can be parsed safely regardless of the system code page.

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$WarningPreference = 'SilentlyContinue'
try {
    [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
} catch { }

$errors = New-Object System.Collections.ArrayList

function Add-CollectorError {
    param([string]$Section, $ErrorRecord)
    $message = ''
    if ($null -ne $ErrorRecord) {
        if ($ErrorRecord.Exception -and $ErrorRecord.Exception.Message) {
            $message = [string]$ErrorRecord.Exception.Message
        } else {
            $message = [string]$ErrorRecord
        }
    }
    if (-not $message) { $message = 'Unknown error' }
    [void]$errors.Add(($Section + ': ' + ($message -replace '\s+', ' ').Trim()))
}

function Convert-ToIso {
    param($Value, [string]$Format = 'yyyy-MM-dd')
    if ($null -eq $Value) { return $null }
    try {
        return ([datetime]$Value).ToString($Format, [System.Globalization.CultureInfo]::InvariantCulture)
    } catch {
        return $null
    }
}

function Clean-Text {
    param($Value)
    if ($null -eq $Value) { return $null }
    return ([string]$Value).Trim()
}

# ---------------------------------------------------------------------------
# Computer / product
# ---------------------------------------------------------------------------
$computer = $null
try {
    $cs = Get-CimInstance -ClassName Win32_ComputerSystem -ErrorAction Stop | Select-Object -First 1
    if ($cs) {
        $computer = [PSCustomObject]@{
            manufacturer           = Clean-Text $cs.Manufacturer
            model                  = Clean-Text $cs.Model
            total_physical_memory  = $cs.TotalPhysicalMemory
            number_of_processors   = $cs.NumberOfProcessors
            number_of_logical_cpu  = $cs.NumberOfLogicalProcessors
            pc_system_type         = $cs.PCSystemType
            domain                 = Clean-Text $cs.Domain
            part_of_domain         = $cs.PartOfDomain
        }
    }
} catch { Add-CollectorError 'computer' $_ }

$product = $null
try {
    $cp = Get-CimInstance -ClassName Win32_ComputerSystemProduct -ErrorAction Stop | Select-Object -First 1
    if ($cp) {
        $product = [PSCustomObject]@{
            name               = Clean-Text $cp.Name
            vendor             = Clean-Text $cp.Vendor
            version            = Clean-Text $cp.Version
            identifying_number = Clean-Text $cp.IdentifyingNumber
        }
    }
} catch { Add-CollectorError 'product' $_ }

# ---------------------------------------------------------------------------
# Mainboard / BIOS
# ---------------------------------------------------------------------------
$baseboard = $null
try {
    $bb = Get-CimInstance -ClassName Win32_BaseBoard -ErrorAction Stop | Select-Object -First 1
    if ($bb) {
        $baseboard = [PSCustomObject]@{
            manufacturer = Clean-Text $bb.Manufacturer
            product      = Clean-Text $bb.Product
            version      = Clean-Text $bb.Version
            serial       = Clean-Text $bb.SerialNumber
        }
    }
} catch { Add-CollectorError 'baseboard' $_ }

$bios = $null
try {
    $b = Get-CimInstance -ClassName Win32_BIOS -ErrorAction Stop | Select-Object -First 1
    if ($b) {
        $bios = [PSCustomObject]@{
            manufacturer        = Clean-Text $b.Manufacturer
            name                = Clean-Text $b.Name
            smbios_version      = Clean-Text $b.SMBIOSBIOSVersion
            version             = Clean-Text $b.Version
            release_date        = Convert-ToIso $b.ReleaseDate 'yyyy-MM-dd'
            smbios_major        = $b.SMBIOSMajorVersion
            smbios_minor        = $b.SMBIOSMinorVersion
            embedded_controller = $b.EmbeddedControllerMajorVersion
        }
    }
} catch { Add-CollectorError 'bios' $_ }

# ---------------------------------------------------------------------------
# CPU
# ---------------------------------------------------------------------------
$cpus = @()
try {
    $cpus = @(Get-CimInstance -ClassName Win32_Processor -ErrorAction Stop | ForEach-Object {
        [PSCustomObject]@{
            name                                        = Clean-Text $_.Name
            manufacturer                                = Clean-Text $_.Manufacturer
            description                                 = Clean-Text $_.Description
            architecture                                = $_.Architecture
            address_width                               = $_.AddressWidth
            data_width                                  = $_.DataWidth
            number_of_cores                             = $_.NumberOfCores
            number_of_enabled_cores                     = $_.NumberOfEnabledCore
            number_of_logical_processors                = $_.NumberOfLogicalProcessors
            max_clock_speed                             = $_.MaxClockSpeed
            current_clock_speed                         = $_.CurrentClockSpeed
            ext_clock                                   = $_.ExtClock
            l2_cache_size                               = $_.L2CacheSize
            l3_cache_size                               = $_.L3CacheSize
            socket_designation                          = Clean-Text $_.SocketDesignation
            processor_id                                = Clean-Text $_.ProcessorId
            version                                     = Clean-Text $_.Version
            family                                      = $_.Family
            stepping                                    = $_.Stepping
            revision                                    = $_.Revision
            status                                      = Clean-Text $_.Status
            virtualization_firmware_enabled             = $_.VirtualizationFirmwareEnabled
            vm_monitor_mode_extensions                  = $_.VMMonitorModeExtensions
            second_level_address_translation_extensions = $_.SecondLevelAddressTranslationExtensions
            upgrade_method                              = $_.UpgradeMethod
            load_percentage                             = $_.LoadPercentage
        }
    })
} catch { Add-CollectorError 'cpu' $_ }

# ---------------------------------------------------------------------------
# Memory
# ---------------------------------------------------------------------------
$memoryModules = @()
try {
    $memoryModules = @(Get-CimInstance -ClassName Win32_PhysicalMemory -ErrorAction Stop | ForEach-Object {
        [PSCustomObject]@{
            device_locator        = Clean-Text $_.DeviceLocator
            bank_label            = Clean-Text $_.BankLabel
            capacity              = $_.Capacity
            manufacturer          = Clean-Text $_.Manufacturer
            part_number           = Clean-Text $_.PartNumber
            serial_number         = Clean-Text $_.SerialNumber
            speed                 = $_.Speed
            configured_clock_speed = $_.ConfiguredClockSpeed
            smbios_memory_type    = $_.SMBIOSMemoryType
            memory_type           = $_.MemoryType
            form_factor           = $_.FormFactor
            data_width            = $_.DataWidth
            total_width           = $_.TotalWidth
            configured_voltage    = $_.ConfiguredVoltage
            min_voltage           = $_.MinVoltage
            max_voltage           = $_.MaxVoltage
            type_detail           = $_.TypeDetail
        }
    })
} catch { Add-CollectorError 'memory' $_ }

$memoryArrays = @()
try {
    $memoryArrays = @(Get-CimInstance -ClassName Win32_PhysicalMemoryArray -ErrorAction Stop | ForEach-Object {
        [PSCustomObject]@{
            memory_devices          = $_.MemoryDevices
            max_capacity            = $_.MaxCapacity
            max_capacity_ex         = $_.MaxCapacityEx
            memory_error_correction = $_.MemoryErrorCorrection
            use                     = $_.Use
            location                = $_.Location
            tag                     = Clean-Text $_.Tag
        }
    })
} catch { Add-CollectorError 'memory_array' $_ }

# ---------------------------------------------------------------------------
# GPU (+ registry VRAM, because Win32_VideoController.AdapterRAM is 32-bit)
# ---------------------------------------------------------------------------
$videoControllers = @()
try {
    $videoControllers = @(Get-CimInstance -ClassName Win32_VideoController -ErrorAction Stop | ForEach-Object {
        [PSCustomObject]@{
            name                        = Clean-Text $_.Name
            adapter_compatibility       = Clean-Text $_.AdapterCompatibility
            adapter_ram                 = $_.AdapterRAM
            driver_version              = Clean-Text $_.DriverVersion
            driver_date                 = Convert-ToIso $_.DriverDate 'yyyy-MM-dd'
            video_processor             = Clean-Text $_.VideoProcessor
            pnp_device_id               = Clean-Text $_.PNPDeviceID
            status                      = Clean-Text $_.Status
            current_horizontal_resolution = $_.CurrentHorizontalResolution
            current_vertical_resolution = $_.CurrentVerticalResolution
            current_refresh_rate        = $_.CurrentRefreshRate
            video_mode_description      = Clean-Text $_.VideoModeDescription
            inf_filename                = Clean-Text $_.InfFilename
        }
    })
} catch { Add-CollectorError 'gpu' $_ }

$gpuRegistry = @()
try {
    $classPath = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
    if (Test-Path $classPath) {
        $gpuRegistry = @(Get-ChildItem -Path $classPath -ErrorAction SilentlyContinue | ForEach-Object {
            $props = Get-ItemProperty -Path $_.PSPath -ErrorAction SilentlyContinue
            if ($props -and $props.DriverDesc) {
                $qw = $null
                $legacy = $null
                try {
                    if ($null -ne $props.'HardwareInformation.qwMemorySize') {
                        $qw = [uint64]$props.'HardwareInformation.qwMemorySize'
                    }
                } catch { }
                try {
                    if ($null -ne $props.'HardwareInformation.MemorySize') {
                        $rawLegacy = $props.'HardwareInformation.MemorySize'
                        if ($rawLegacy -is [byte[]]) {
                            if ($rawLegacy.Length -ge 4) {
                                $legacy = [uint64][BitConverter]::ToUInt32($rawLegacy, 0)
                            }
                        } else {
                            $legacy = [uint64]$rawLegacy
                        }
                    }
                } catch { }
                [PSCustomObject]@{
                    key                = $_.PSChildName
                    driver_desc        = Clean-Text $props.DriverDesc
                    matching_device_id = Clean-Text $props.MatchingDeviceId
                    memory_size_qw     = $qw
                    memory_size_legacy = $legacy
                }
            }
        })
    }
} catch { Add-CollectorError 'gpu_registry' $_ }

# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------
function Convert-ToBusLabel {
    param($Value)
    if ($null -eq $Value) { return $null }
    if ($Value -is [string]) { return $Value }
    $map = @{
        0 = 'Unknown'; 1 = 'SCSI'; 2 = 'ATAPI'; 3 = 'ATA'; 4 = '1394'; 5 = 'SSA'; 6 = 'Fibre Channel';
        7 = 'USB'; 8 = 'RAID'; 9 = 'iSCSI'; 10 = 'SAS'; 11 = 'SATA'; 12 = 'SD'; 13 = 'MMC'; 14 = 'Virtual';
        15 = 'File Backed Virtual'; 16 = 'Storage Spaces'; 17 = 'NVMe'; 18 = 'SCM'; 19 = 'UFS'
    }
    $n = 0
    if ([int]::TryParse([string]$Value, [ref]$n) -and $map.ContainsKey($n)) { return $map[$n] }
    return [string]$Value
}

function Convert-ToMediaLabel {
    param($Value)
    if ($null -eq $Value) { return $null }
    if ($Value -is [string]) { return $Value }
    $map = @{ 0 = 'Unspecified'; 3 = 'HDD'; 4 = 'SSD'; 5 = 'SCM' }
    $n = 0
    if ([int]::TryParse([string]$Value, [ref]$n) -and $map.ContainsKey($n)) { return $map[$n] }
    return [string]$Value
}

$physicalDisks = @()
try {
    $physicalDisks = @(Get-PhysicalDisk -ErrorAction Stop | ForEach-Object {
        # S.M.A.R.T / độ tin cậy (có thể cần quyền Administrator; bỏ qua nếu lỗi).
        $rel = $null
        try { $rel = $_ | Get-StorageReliabilityCounter -ErrorAction Stop } catch { $rel = $null }
        $smartTemp = $null; $smartPoh = $null; $smartWear = $null
        $smartStartStop = $null; $smartLoadUnload = $null
        $smartReadErr = $null; $smartReadErrUnc = $null
        $smartWriteErr = $null; $smartWriteErrUnc = $null
        if ($rel) {
            $smartTemp = $rel.Temperature
            $smartPoh = $rel.PowerOnHours
            $smartWear = $rel.Wear
            $smartStartStop = $rel.StartStopCycles
            $smartLoadUnload = $rel.LoadUnloadCycles
            $smartReadErr = $rel.ReadErrorsTotal
            $smartReadErrUnc = $rel.ReadErrorsUncorrected
            $smartWriteErr = $rel.WriteErrorsTotal
            $smartWriteErrUnc = $rel.WriteErrorsUncorrected
        }
        [PSCustomObject]@{
            device_id                 = Clean-Text $_.DeviceId
            friendly_name             = Clean-Text $_.FriendlyName
            serial_number             = Clean-Text $_.SerialNumber
            media_type                = Convert-ToMediaLabel $_.MediaType
            bus_type                  = Convert-ToBusLabel $_.BusType
            size                      = $_.Size
            spindle_speed             = $_.SpindleSpeed
            health_status             = Clean-Text $_.HealthStatus
            operational_status        = $_.OperationalStatus
            firmware_version          = Clean-Text $_.FirmwareVersion
            temperature_c             = $smartTemp
            power_on_hours            = $smartPoh
            wear_percent              = $smartWear
            start_stop_cycles         = $smartStartStop
            load_unload_cycles        = $smartLoadUnload
            read_errors_total         = $smartReadErr
            read_errors_uncorrected   = $smartReadErrUnc
            write_errors_total        = $smartWriteErr
            write_errors_uncorrected  = $smartWriteErrUnc
        }
    })
} catch { Add-CollectorError 'physical_disk' $_ }

$logicalDisks = @()
try {
    $logicalDisks = @(Get-CimInstance -ClassName Win32_LogicalDisk -ErrorAction Stop | ForEach-Object {
        [PSCustomObject]@{
            device_id           = Clean-Text $_.DeviceID
            drive_type          = $_.DriveType
            volume_name         = Clean-Text $_.VolumeName
            file_system         = Clean-Text $_.FileSystem
            size                = $_.Size
            free_space          = $_.FreeSpace
            volume_serial       = Clean-Text $_.VolumeSerialNumber
            description         = Clean-Text $_.Description
            provider_name       = Clean-Text $_.ProviderName
        }
    })
} catch { Add-CollectorError 'logical_disk' $_ }

# Map logical drive letters to their physical disk using WMI associations.
$logicalByDevice = @{}
foreach ($ld in $logicalDisks) {
    if ($ld.device_id) { $logicalByDevice[[string]$ld.device_id] = $ld }
}
$lettersByPartition = @{}
try {
    foreach ($rel in @(Get-CimInstance -ClassName Win32_LogicalDiskToPartition -ErrorAction Stop)) {
        $partId = [string]$rel.Antecedent.DeviceID
        $letter = [string]$rel.Dependent.DeviceID
        if (-not $partId -or -not $letter) { continue }
        if (-not $lettersByPartition.ContainsKey($partId)) {
            $lettersByPartition[$partId] = New-Object System.Collections.ArrayList
        }
        [void]$lettersByPartition[$partId].Add($letter)
    }
} catch { Add-CollectorError 'logical_to_partition' $_ }

$volumesByDisk = @{}
try {
    foreach ($rel in @(Get-CimInstance -ClassName Win32_DiskDriveToDiskPartition -ErrorAction Stop)) {
        $diskId = [string]$rel.Antecedent.DeviceID
        $partId = [string]$rel.Dependent.DeviceID
        if (-not $diskId -or -not $partId) { continue }
        if (-not $lettersByPartition.ContainsKey($partId)) { continue }
        if (-not $volumesByDisk.ContainsKey($diskId)) {
            $volumesByDisk[$diskId] = New-Object System.Collections.ArrayList
        }
        foreach ($letter in $lettersByPartition[$partId]) {
            if ($logicalByDevice.ContainsKey($letter)) {
                [void]$volumesByDisk[$diskId].Add($logicalByDevice[$letter])
            }
        }
    }
} catch { Add-CollectorError 'disk_to_partition' $_ }

$diskDrives = @()
try {
    $diskDrives = @(Get-CimInstance -ClassName Win32_DiskDrive -ErrorAction Stop | ForEach-Object {
        $diskKey = [string]$_.DeviceID
        $vols = @()
        if ($volumesByDisk.ContainsKey($diskKey)) {
            $vols = @($volumesByDisk[$diskKey] | Sort-Object device_id)
        }
        [PSCustomObject]@{
            index              = $_.Index
            device_id          = Clean-Text $_.DeviceID
            model              = Clean-Text $_.Model
            caption            = Clean-Text $_.Caption
            size               = $_.Size
            interface_type     = Clean-Text $_.InterfaceType
            media_type         = Clean-Text $_.MediaType
            serial_number      = Clean-Text $_.SerialNumber
            firmware_revision  = Clean-Text $_.FirmwareRevision
            partitions         = $_.Partitions
            bytes_per_sector   = $_.BytesPerSector
            manufacturer       = Clean-Text $_.Manufacturer
            pnp_device_id      = Clean-Text $_.PNPDeviceID
            status             = Clean-Text $_.Status
            volumes            = @($vols)
        }
    })
} catch { Add-CollectorError 'disk_drive' $_ }

# ---------------------------------------------------------------------------
# Operating system
# ---------------------------------------------------------------------------
$os = $null
try {
    $o = Get-CimInstance -ClassName Win32_OperatingSystem -ErrorAction Stop | Select-Object -First 1
    if ($o) {
        $os = [PSCustomObject]@{
            caption                 = Clean-Text $o.Caption
            version                 = Clean-Text $o.Version
            build_number            = Clean-Text $o.BuildNumber
            os_architecture         = Clean-Text $o.OSArchitecture
            install_date            = Convert-ToIso $o.InstallDate 'yyyy-MM-dd'
            last_boot_up_time       = Convert-ToIso $o.LastBootUpTime 'yyyy-MM-ddTHH:mm:ss'
            csd_version             = Clean-Text $o.CSDVersion
            total_visible_memory_kb = $o.TotalVisibleMemorySize
            free_physical_memory_kb = $o.FreePhysicalMemory
            system_drive            = Clean-Text $o.SystemDrive
            windows_directory       = Clean-Text $o.WindowsDirectory
            product_type            = $o.ProductType
            os_language            = $o.OSLanguage
            muilanguages            = @($o.MUILanguages)
            local_date_time         = Convert-ToIso $o.LocalDateTime 'yyyy-MM-ddTHH:mm:ss'
        }
    }
} catch { Add-CollectorError 'os' $_ }

$windows = $null
try {
    $w = Get-ItemProperty -Path 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -ErrorAction Stop
    $windows = [PSCustomObject]@{
        product_name       = Clean-Text $w.ProductName
        display_version    = Clean-Text $w.DisplayVersion
        release_id         = Clean-Text $w.ReleaseId
        current_build      = Clean-Text $w.CurrentBuild
        current_build_number = Clean-Text $w.CurrentBuildNumber
        ubr                = $w.UBR
        edition_id         = Clean-Text $w.EditionID
        installation_type  = Clean-Text $w.InstallationType
        registered_owner   = Clean-Text $w.RegisteredOwner
        csd_version        = Clean-Text $w.CSDVersion
    }
} catch { Add-CollectorError 'windows_registry' $_ }

# ---------------------------------------------------------------------------
# Emit
# ---------------------------------------------------------------------------
$result = [PSCustomObject]@{
    errors            = @($errors)
    computer          = $computer
    product           = $product
    baseboard         = $baseboard
    bios              = $bios
    cpus              = @($cpus)
    memory_modules    = @($memoryModules)
    memory_arrays     = @($memoryArrays)
    video_controllers = @($videoControllers)
    gpu_registry      = @($gpuRegistry)
    disk_drives       = @($diskDrives)
    physical_disks    = @($physicalDisks)
    logical_disks     = @($logicalDisks)
    os                = $os
    windows           = $windows
}

$result | ConvertTo-Json -Depth 8 -Compress
