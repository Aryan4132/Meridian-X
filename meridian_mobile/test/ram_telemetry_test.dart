import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:meridian_mobile/models/ram_telemetry.dart';

const _sample = '''MemTotal:        7864320 kB
MemFree:          512000 kB
MemAvailable:    3145728 kB
Buffers:          102400 kB
''';

void main() {
  test('parses total and available memory from /proc/meminfo', () {
    final r = parseMeminfo(_sample)!;
    expect(r.totalMb, 7680);
    expect(r.availableMb, 3072);
  });

  test('falls back to MemFree and rejects incomplete input', () {
    expect(parseMeminfo('MemTotal: 2048 kB\nMemFree: 1024 kB\n')!.availableMb, 1);
    expect(parseMeminfo('garbage'), isNull);
  });

  test('controller uses the real device figures instead of defaults', () async {
    final dir = await Directory.systemTemp.createTemp('meminfo_');
    final file = File('${dir.path}/meminfo')..writeAsStringSync(_sample);
    final c = RamTelemetryController(meminfoPath: file.path);
    await c.refresh();
    expect(c.state.telemetry.totalRamMb, 7680);
    expect(c.state.telemetry.freeRamMb, 3072);
    c.dispose();
    await dir.delete(recursive: true);
  });
}
