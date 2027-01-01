part of '../store_screens.dart';

class _Access extends StatefulWidget {
  const _Access({
    super.key,
    required this.phone,
    required this.verify,
    required this.available,
  });
  final bool available;
  final StorePhone phone;
  final Future<bool> Function(String, String) verify;

  @override
  State<_Access> createState() => _AccessState();
}

class _AccessState extends State<_Access> {
  final _email = TextEditingController();
  final _password = TextEditingController();
  final _key = GlobalKey<FormState>();
  bool _obscured = true, _busy = false;
  String? _error;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!widget.available || _busy || !_key.currentState!.validate()) return;
    FocusScope.of(context).unfocus();
    setState(() {
      _busy = true;
      _obscured = true;
      _error = null;
    });
    bool approved = false;
    try {
      approved = await widget.verify(_email.text.trim(), _password.text);
    } on Exception {
      // Never log a password, email or provider response on the shared phone.
    }
    if (!mounted || widget.phone.page != PhonePage.access) return;
    _password.clear();
    if (approved) {
      await widget.phone.connect();
    } else {
      setState(() {
        _busy = false;
        _error = 'Couldn’t sign in. Check your details and try again.';
      });
    }
  }

  Widget _field({required bool password}) {
    final title = password ? 'Password' : 'Email';
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(title, style: _type(15, weight: 580, color: _espresso)),
        const SizedBox(height: 8),
        TextFormField(
          enabled: widget.available && !_busy,
          controller: password ? _password : _email,
          obscureText: password && _obscured,
          autocorrect: false,
          enableSuggestions: false,
          autofillHints: null,
          keyboardType: password
              ? TextInputType.visiblePassword
              : TextInputType.emailAddress,
          textInputAction: password
              ? TextInputAction.done
              : TextInputAction.next,
          style: _type(16, color: _espresso),
          validator: (value) {
            if (password)
              return (value ?? '').isEmpty ? 'Enter your password.' : null;
            return RegExp(
                  r'^[^\s@]+@[^\s@]+\.[^\s@]+$',
                ).hasMatch(value?.trim() ?? '')
                ? null
                : 'Enter a valid email address.';
          },
          onFieldSubmitted: password ? (_) => _submit() : null,
          decoration: InputDecoration(
            hintText: password ? 'Your password' : 'you@example.com',
            hintStyle: _type(16, color: const Color(0xff716960), weight: 400),
            filled: true,
            fillColor: const Color(0xfffefcf9),
            contentPadding: const EdgeInsets.symmetric(
              horizontal: 17,
              vertical: 18,
            ),
            enabledBorder: OutlineInputBorder(
              borderSide: const BorderSide(color: Color(0xffada9a1)),
              borderRadius: BorderRadius.circular(9),
            ),
            border: OutlineInputBorder(borderRadius: BorderRadius.circular(9)),
            focusedBorder: OutlineInputBorder(
              borderSide: const BorderSide(color: _espresso, width: 1.6),
              borderRadius: BorderRadius.circular(9),
            ),
            suffixIcon: password
                ? TextButton(
                    style: TextButton.styleFrom(
                      minimumSize: const Size(72, 48),
                    ),
                    onPressed: _busy || !widget.available
                        ? null
                        : () => setState(() => _obscured = !_obscured),
                    child: Text(
                      _obscured ? 'Show' : 'Hide',
                      style: _type(14, weight: 600, color: _espresso),
                    ),
                  )
                : null,
          ),
        ),
      ],
    );
  }

  @override
  Widget build(BuildContext context) => Stack(
    fit: StackFit.expand,
    children: [
      Image.asset(
        'assets/collection/access.png',
        fit: BoxFit.cover,
        alignment: Alignment.bottomCenter,
        excludeFromSemantics: true,
      ),
      SafeArea(
        child: SingleChildScrollView(
          primary: false,
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 490),
              child: Column(
                children: [
                  _header(widget.phone, showBrand: false),
                  const SizedBox(height: 4),
                  Image.asset(
                    'assets/collection/origami.png',
                    width: 60,
                    height: 60,
                    excludeFromSemantics: true,
                  ),
                  const SizedBox(height: 12),
                  _brand(178),
                  Padding(
                    padding: const EdgeInsets.fromLTRB(26, 28, 26, 30),
                    child: Form(
                      key: _key,
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          Text(
                            'Welcome back',
                            style: _type(
                              34,
                              weight: 650,
                              spacing: -1,
                              color: _espresso,
                            ),
                          ),
                          const SizedBox(height: 7),
                          Text(
                            widget.available
                                ? 'Sign in with your store email.'
                                : 'This phone needs store setup before sign-in.',
                            style: _type(
                              16,
                              color: const Color(0xff584e45),
                              weight: 400,
                            ),
                          ),
                          const SizedBox(height: 23),
                          _field(password: false),
                          const SizedBox(height: 19),
                          _field(password: true),
                          if (_error != null)
                            Padding(
                              padding: const EdgeInsets.only(top: 12),
                              child: Semantics(
                                liveRegion: true,
                                child: Text(
                                  _error!,
                                  style: _type(
                                    14,
                                    color: const Color(0xff882726),
                                  ),
                                ),
                              ),
                            ),
                          const SizedBox(height: 21),
                          FilledButton(
                            onPressed: _busy || !widget.available
                                ? null
                                : _submit,
                            style: FilledButton.styleFrom(
                              backgroundColor: _espresso,
                              disabledBackgroundColor: _espresso,
                              minimumSize: const Size(0, 58),
                              shape: RoundedRectangleBorder(
                                borderRadius: BorderRadius.circular(9),
                              ),
                            ),
                            child: Text(
                              _busy ? 'SIGNING IN…' : 'SIGN IN',
                              style: _type(
                                15,
                                weight: 580,
                                spacing: 3,
                                color: const Color(0xfff8f3ed),
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    ],
  );
}
