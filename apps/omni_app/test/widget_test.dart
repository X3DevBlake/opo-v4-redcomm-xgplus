import 'package:flutter_test/flutter_test.dart';
import 'package:omni_app/main.dart';

void main() {
  testWidgets('OmniApp renders all 4 tabs cleanly', (WidgetTester tester) async {
    await tester.pumpWidget(const OmniApp());
    await tester.pump(const Duration(milliseconds: 200));

    expect(find.text('OPO Omni v4'), findsOneWidget);
    expect(find.text('Chat'), findsWidgets);

    // Navigate to Device / CU
    await tester.tap(find.text('Device / CU').first);
    await tester.pump(const Duration(milliseconds: 200));
    expect(find.text('Loopback Daemon (127.0.0.1)'), findsOneWidget);

    // Navigate to Plugins / Antigravity Parity
    await tester.tap(find.text('Plugins').first);
    await tester.pump(const Duration(milliseconds: 200));
    expect(find.text('Antigravity Capability Parity & Connectors'), findsOneWidget);

    // Navigate to Train / CLI
    await tester.tap(find.text('Train / CLI').first);
    await tester.pump(const Duration(milliseconds: 200));
    expect(find.text('Windows PowerShell One-Liner'), findsOneWidget);
  });
}
