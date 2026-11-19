import 'dart:convert';

/// Connection details read from the desktop's pairing QR code.
class PairingInfo {
  final String wsUrl;
  final String token;

  const PairingInfo({required this.wsUrl, required this.token});

  /// Accepts what the desktop encodes: `meridian://pair?url=<ws url>&token=<t>`
  /// (url may or may not be percent-encoded) or the JSON pairing payload
  /// `{"url": ..., "token": ...}`. Returns null for anything else.
  static PairingInfo? parse(String? raw) {
    final text = raw?.trim() ?? '';
    if (text.isEmpty) return null;

    if (text.startsWith('{')) {
      try {
        final data = jsonDecode(text);
        if (data is Map) {
          final url = (data['url'] ?? data['ws_url'])?.toString() ?? '';
          final token = data['token']?.toString() ?? '';
          if (_isWsUrl(url)) return PairingInfo(wsUrl: url, token: token);
          final uri = data['pairing_uri']?.toString();
          if (uri != null) return parse(uri);
        }
      } catch (_) {}
      return null;
    }

    if (!text.toLowerCase().startsWith('meridian://pair')) return null;
    final query = text.contains('?') ? text.substring(text.indexOf('?') + 1) : '';
    String? url;
    String token = '';
    for (final part in query.split('&')) {
      final eq = part.indexOf('=');
      if (eq <= 0) continue;
      final key = part.substring(0, eq);
      final value = Uri.decodeQueryComponent(part.substring(eq + 1));
      if (key == 'url') url = value;
      if (key == 'token') token = value;
    }
    if (url == null || !_isWsUrl(url)) return null;
    return PairingInfo(wsUrl: url, token: token);
  }

  static bool _isWsUrl(String url) => url.startsWith('ws://') || url.startsWith('wss://');
}
