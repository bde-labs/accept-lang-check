import json
import random
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(value=b'', *args):
    if isinstance(value, str):
        value = value.encode('utf-8')
    return subprocess.run([sys.executable, '-B', '-m', 'accept_lang_check', *args, '-'], input=value, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=ROOT)


def expected(*lines):
    return ('\n'.join(lines) + '\n').encode()


def item(code, detail, value, pos=1):
    return 'finding {} {} {} {}'.format(pos, code, detail, json.dumps(value, ensure_ascii=True))


class CliTests(unittest.TestCase):
    def assert_case(self, value, lines, code=0, args=(), stderr=b''):
        result = run(value, *args)
        self.assertEqual(result.returncode, code)
        self.assertEqual(result.stdout, expected(*lines) if lines else b'')
        self.assertEqual(result.stderr, stderr)


def add(name, value, lines, code=0, args=(), stderr=b''):
    def test(self):
        self.assert_case(value, lines, code, args, stderr)
    setattr(CliTests, 'test_' + name, test)


def good(name, value):
    add(name, value, ['verdict pass'])


def bad(name, value, code, detail):
    add(name, value, [item(code, detail, value), 'verdict fail'], 1)


def info(name, value, code, detail):
    add(name, value, [item(code, detail, value), 'verdict pass'])


good('clean_rfc_no_finding', 'da, en-gb;q=0.8, en;q=0.7')
good('clean_mixed_case_weight_no_finding', 'en-us, en-BA;q=0.1')
good('blank_value_pass', '')
good('header_name_prefix_stripped', '  Accept-Language : en')
good('header_name_lower_and_tabs', '\taccept-language\t:\ten')
bad('longer_name_not_stripped', 'Accept-Languages:en', 'bad-range', 'bad-character')
for name, val in [('internal_newline_not_text', b'en\nfr'), ('nul_not_text', b'en\x00'), ('bad_utf8_not_text', b'\xff'), ('bom_not_text', chr(0xfeff) + 'en'), ('fef_inside_value_not_text', 'en' + chr(0xfeff))]:
    add(name, val, [], 2, stderr=b'error not-text\n')
good('stdin_dash', 'en')
for name, val, detail in [('underscore_separator_en_us','en_US','underscore-separator'),('underscore_leading_token','_abc','underscore-separator'),('subtag_too_long_nine','abcdefghi','subtag-too-long'),('empty_subtag_trailing_hyphen','en-','empty-subtag'),('empty_subtag_double_hyphen','en--us','empty-subtag'),('leading_digit','1en','leading-digit'),('digit_inside_first_subtag','e1','bad-character'),('bad_character_bang','en!','bad-character'),('bad_character_plus','en+us','bad-character'),('bad_character_star_glued','*en','bad-character'),('unicode_digit_not_a_digit','en-'+chr(0x661),'bad-character'),('one_subreason_only','_abcdefghi','underscore-separator')]:
    bad(name, val, 'bad-range', detail)
good('eight_letters_pass', 'abcdefgh')
for name, val in [('qvalue_one_point_five','en;q=1.5'),('qvalue_four_digits','en;q=0.1234'),('qvalue_dot_five','en;q=.5'),('qvalue_leading_zero','en;q=01'),('qvalue_one_point_zero_zero_one','en;q=1.001')]:
    bad(name, val, 'bad-weight', 'bad-qvalue')
good('qvalue_one_point_zero_zero_zero_pass', 'en;q=1.000')
good('ows_around_semicolon_pass', 'en ; q=0.8')
info('excluded_q_zero', 'en;q=0', 'excluded', 'q-zero')
add('star_q_zero_info_only', '*;q=0', [item('not-well-formed-tag','grammar','*;q=0'), item('excluded','q-zero','*;q=0'), 'verdict pass'])
for name, val, code, detail in [('duplicate_q','en;q=0.8;q=0.1','bad-weight','duplicate-q'),('missing_equals','en;q','bad-weight','missing-equals'),('space_before_equals_missing_equals','en;q =0.8','bad-weight','missing-equals'),('unknown_parameter_name','en;x=1','unknown-parameter','x'),('unknown_parameter_bad_name','en;@=1','unknown-parameter','bad-name'),('empty_parameter_bad_name','en;','unknown-parameter','bad-name'),('empty_range_before_semicolon',';q=0.8','bad-range','empty-subtag'),('ows_before_equals_other_name','en;x =1','unknown-parameter','bad-name'),('duplicate_q_after_valid_q','en;q=0.5;q','bad-weight','duplicate-q')]:
    bad(name, val, code, detail)
add('duplicate_range_second_only', 'en, EN;q=0.5', [item('duplicate-range','same-range','EN;q=0.5',2), 'verdict pass'])
info('one_letter_not_well_formed', 'e', 'not-well-formed-tag', 'grammar')
info('star_not_well_formed', '*', 'not-well-formed-tag', 'grammar')
for name, val in [('grandfathered_irregular_pass','i-klingon'),('grandfathered_en_gb_oed_pass','en-GB-oed'),('grandfathered_regular_pass','art-lojban'),('private_use_pass','x-foo'),('script_region_private_pass','zh-Hant-CN-x-private1-private2'),('q_parameter_uppercase_pass','en;Q=0.5')]:
    good(name, val)
add('empty_element_middle', 'da,,en', [item('empty-element','ignored','',2), 'verdict pass'])
add('trailing_comma_empty_element', 'en,', [item('empty-element','ignored','',2), 'verdict pass'])
add('only_commas_three_empty', ',,', [item('empty-element','ignored','',i) for i in range(1,4)] + ['verdict pass'])
add('whitespace_only_is_empty_element', '   ', [item('empty-element','ignored',''), 'verdict pass'])
add('bad_range_still_checks_weight', 'en_US;q=1.5', [item('bad-range','underscore-separator','en_US;q=1.5'), item('bad-weight','bad-qvalue','en_US;q=1.5'), 'verdict fail'], 1)
add('duplicate_range_on_bad_range', 'en_US, en_US', [item('bad-range','underscore-separator','en_US'), item('duplicate-range','same-range','en_US',2), item('bad-range','underscore-separator','en_US',2), 'verdict fail'], 1)
for name in ('excluded_still_prints_beside_unknown_parameter','excluded_beside_unknown_parameter_order'):
    add(name, 'en;q=0;foo=1', [item('unknown-parameter','foo','en;q=0;foo=1'), item('excluded','q-zero','en;q=0;foo=1'), 'verdict fail'], 1)
add('unknown_parameter_blocks_match', 'en;x=1', [item('unknown-parameter','x','en;x=1'), 'basic none', 'lookup none', 'verdict fail'], 1, ('--supported','en'))
add('oversize_1025_bytes', 'en'+' '*1023, ['finding 0 oversize bytes=1025/1024 items=1/100 ""','verdict fail'], 1)
good('bytes_1024_not_oversize', 'en'+' '*1022)
add('flag_max_items_1', 'en,fr', ['finding 0 oversize bytes=5/1024 items=2/1 ""','verdict fail'], 1, ('--max-items','1'))
add('flag_max_bytes_1', 'en', ['finding 0 oversize bytes=2/1 items=1/100 ""','verdict fail'], 1, ('--max-bytes','1'))
for name, args in [('flag_zero_arguments',('--max-items','0')),('flag_leading_zero_arguments',('--max-bytes','01')),('flag_digit_cap_before_int',('--max-bytes','1234567890')),('supported_rejects_empty_piece',('--supported','en,')),('supported_rejects_duplicate',('--supported','en,EN')),('supported_rejects_star',('--supported','*')),('default_requires_supported',('--default','en'))]:
    add(name, 'en', [], 2, args, b'error arguments\n')
add('weight_order_picks_higher','fr;q=0.5, en;q=0.9',['basic en','lookup en','verdict pass'],args=('--supported','fr,en'))
add('tie_keeps_header_order','fr, en',['finding 0 tie-order weights=1000 ""','basic fr','lookup fr','verdict pass'],args=('--supported','en,fr'))
add('tie_q_and_omitted_weight','fr;q=1, en',['finding 0 tie-order weights=1000 ""','basic fr','lookup fr','verdict pass'],args=('--supported','en,fr'))
add('q_zero_left_out_of_match','en;q=0, fr;q=0.5',[item('excluded','q-zero','en;q=0'),'basic fr','lookup fr','verdict pass'],args=('--supported','en,fr'))
add('lookup_fallback_en_gb','en-gb',['finding 0 scheme-differs basic=none lookup=en ""','basic none','lookup en','verdict pass'],args=('--supported','en'))
add('en_gb_no_en_when_en_missing','en-gb',['finding 0 en-gb-no-en range=en-gb ""','basic none','lookup none','verdict pass'],args=('--supported','fr'))
add('en_gb_no_en_absent_when_en_present','en-gb',['finding 0 scheme-differs basic=none lookup=en ""','basic none','lookup en','verdict pass'],args=('--supported','en'))
add('star_basic_any_tag_lookup_skips','*, en',[item('not-well-formed-tag','grammar','*'),'finding 0 tie-order weights=1000 ""','finding 0 scheme-differs basic=fr lookup=en ""','basic fr','lookup en','verdict pass'],args=('--supported','fr,en'))
for name, default in [('star_only_uses_default_for_lookup','de'),('default_trims_spaces',' de ')]:
    add(name,'*',[item('not-well-formed-tag','grammar','*'),'finding 0 scheme-differs basic=fr lookup=de ""','basic fr','lookup de','verdict pass'],args=('--supported','fr','--default',default))
add('basic_prefix_versus_lookup_exact','en',['finding 0 scheme-differs basic=en-US lookup=none ""','basic en-US','lookup none','verdict pass'],args=('--supported','en-US'))
add('lookup_truncates_singleton_with_trailing','zh-Hant-CN-x-private1-private2',['finding 0 scheme-differs basic=none lookup=zh ""','basic none','lookup zh','verdict pass'],args=('--supported','zh'))
add('clean_header_with_supported_picks_en','da, en-gb;q=0.8, en;q=0.7',['basic en','lookup en','verdict pass'],args=('--supported','en,fr'))
add('supported_trims_pieces','en',['basic en','lookup en','verdict pass'],args=('--supported','fr, en'))
add('tie_order_only_repeated_weights','en;q=0.9, fr;q=0.5, de;q=0.5',['finding 0 tie-order weights=500 ""','basic en','lookup en','verdict pass'],args=('--supported','en,fr,de'))

def test_trailing_lf_cr_and_crlf_stripped(self):
    for suffix in ('\n', '\r', '\r\n'):
        self.assert_case('en' + suffix, ['verdict pass'])


def test_supported_rejects_ill_formed(self):
    for value in ('e', chr(0x212a) * 2, 'en-' + chr(0x212a)):
        self.assert_case('en', [], 2, ('--supported', ' ' + value + ' '), b'error arguments\n')


def test_default_rejects_ill_formed(self):
    for value in ('e', chr(0x212a) * 2, 'en-' + chr(0x212a)):
        self.assert_case('en', [], 2, ('--supported', 'en', '--default', ' ' + value + ' '), b'error arguments\n')


def test_excluded_q_zeros(self):
    for suffix in ('0.', '0.0', '0.00', '0.000'):
        value = 'en;q=' + suffix
        self.assert_case(value, [item('excluded','q-zero',value), 'verdict pass'])


def test_qvalue_one_thousandth_is_matchable(self):
    self.assert_case('en;q=0.001', ['verdict pass'])
    self.assert_case('en;q=0.001', ['basic en','lookup en','verdict pass'], args=('--supported','en'))
    self.assert_case('none, en', ['finding 0 tie-order weights=1000 ""', 'basic none', 'lookup none', 'verdict pass'], args=('--supported','none,en'))


def test_missing_file_unreadable(self):
    result = subprocess.run([sys.executable,'-B','-m','accept_lang_check','missing-file'], cwd=ROOT, capture_output=True)
    self.assertEqual((result.returncode,result.stdout,result.stderr),(2,b'',b'error unreadable\n'))


def test_directory_unreadable(self):
    result = subprocess.run([sys.executable,'-B','-m','accept_lang_check','.'], cwd=ROOT, capture_output=True)
    self.assertEqual((result.returncode,result.stdout,result.stderr),(2,b'',b'error unreadable\n'))


def argument_test(self, args):
    result = subprocess.run([sys.executable,'-B','-m','accept_lang_check',*args], cwd=ROOT, capture_output=True)
    self.assertEqual((result.returncode,result.stdout,result.stderr),(2,b'',b'error arguments\n'))


def test_no_path_arguments(self):
    argument_test(self, [])


def test_extra_path_arguments(self):
    argument_test(self, ['a','b'])


def test_unknown_flag_arguments(self):
    argument_test(self, ['--unknown','a'])


def test_help_exit_0(self):
    result = subprocess.run([sys.executable,'-B','-m','accept_lang_check','--help'], cwd=ROOT, capture_output=True)
    self.assertEqual(result.returncode, 0)
    self.assertTrue(result.stdout.startswith(b'usage: accept-lang-check'))
    self.assertEqual(result.stderr, b'')


def test_version_exact_text(self):
    result = subprocess.run([sys.executable,'-B','-m','accept_lang_check','--version'], cwd=ROOT, capture_output=True)
    self.assertEqual((result.returncode,result.stdout,result.stderr),(0,b'accept-lang-check 0.1.0\n',b''))


def amplifier_test(self, count, threshold=8):
    values = ['_{:07d}'.format(i) for i in range(count)]
    lines = [item('bad-range','underscore-separator',v,i) for i,v in enumerate(values,1)]
    if count >= threshold:
        lines.append('finding 0 amplifier-shape count={}/{} ""'.format(count,threshold))
    lines.append('verdict fail')
    self.assert_case(','.join(values),lines,1,('--min-amplifier',str(threshold)))


def test_amplifier_eight(self):
    amplifier_test(self, 8)


def test_amplifier_seven_absent(self):
    amplifier_test(self, 7)


def test_flag_min_amplifier_2(self):
    amplifier_test(self, 2, 2)


def test_oversize_101_items(self):
    values = ['q' + chr(97+i//26) + chr(97+i%26) + 'a' for i in range(101)]
    self.assert_case(','.join(values), ['finding 0 oversize bytes=504/1024 items=101/100 ""','verdict fail'], 1)


def test_ten_thousand_items_under_two_seconds(self):
    start = time.monotonic()
    result = run(','.join(['_abcdefghi'] * 10000))
    self.assertLess(time.monotonic()-start, 2)
    self.assertEqual(result.returncode, 1)
    self.assertIn(b'oversize', result.stdout)
    self.assertIn(b'amplifier-shape', result.stdout)


def test_fuzz_seed_2861_four_hundred(self):
    # Four hundred CLI processes do not finish inside the 180s export preflight.
    from accept_lang_check.cli import arguments, scan
    parsed = arguments(['-'])
    rng = random.Random(2861)
    alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_,;=.q* \t'
    for _ in range(400):
        value = ''.join(rng.choice(alphabet) for _ in range(rng.randrange(40)))
        lines, code = scan(value, parsed)
        self.assertIn(code, (0, 1))
        self.assertIsInstance(lines, list)


def test_sample_stdout_matches_oracle(self):
    for path, output, code in [('clean-rfc.txt',b'verdict pass\n',0),('bad-range.txt',b'finding 1 bad-range underscore-separator "en_US"\nverdict fail\n',1)]:
        result = subprocess.run([sys.executable,'-B','-m','accept_lang_check','samples/'+path], cwd=ROOT, capture_output=True)
        self.assertEqual((result.stdout,result.returncode),(output,code))


def test_check_uses_own_directory_and_python3_B(self):
    text = (ROOT / 'check').read_text()
    self.assertIn('python3 -B -m unittest discover', text)
    self.assertIn('dirname', text)


def test_pyproject_metadata(self):
    text = (ROOT / 'pyproject.toml').read_text()
    for part in ('name = "accept-lang-check"','version = "0.1.0"','packages = ["accept_lang_check"]','dependencies = []'):
        self.assertIn(part,text)


def test_readme_has_quickstart_and_sample_output(self):
    text = (ROOT / 'README.md').read_text()
    for part in ('Quickstart','verdict pass','What it checks','Scope and non-goals','Contributing'):
        self.assertIn(part,text)


def project_tree_problem(root):
    """Return a problem string, or None when the tree is export-safe.

    A public checkout has a real .git directory. NUL bytes there are normal.
    A symlink still fails, including a symlink named .git. A NUL byte in a
    project file still fails.
    """
    for path in root.rglob('*'):
        rel = path.relative_to(root)
        if '.git' in rel.parts[:-1]:
            continue
        if path.name == '.git' and not path.is_symlink():
            continue
        if path.is_symlink():
            return 'symlink: ' + rel.as_posix()
        if path.name == '__pycache__':
            return 'pycache: ' + rel.as_posix()
        if path.is_file():
            data = path.read_bytes()
            if b'\0' in data:
                return 'nul: ' + rel.as_posix()
            try:
                data.decode('utf-8')
            except UnicodeError:
                return 'utf8: ' + rel.as_posix()
    return None


def test_project_tree_hygiene(self):
    self.assertIsNone(project_tree_problem(ROOT))


def test_git_directory_nul_is_ignored(self):
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        root = Path(tmp)
        git_dir = root / '.git'
        git_dir.mkdir()
        (git_dir / 'index').write_bytes(b'\0')
        (root / 'README.md').write_text('ok\n', encoding='utf-8')
        self.assertIsNone(project_tree_problem(root))


def test_git_file_is_ignored(self):
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        root = Path(tmp)
        (root / '.git').write_text('gitdir: ../other\n', encoding='utf-8')
        (root / 'README.md').write_text('ok\n', encoding='utf-8')
        self.assertIsNone(project_tree_problem(root))


def test_project_file_nul_fails(self):
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        root = Path(tmp)
        (root / 'bad.txt').write_bytes(b'a\0b')
        self.assertEqual(project_tree_problem(root), 'nul: bad.txt')


def test_git_symlink_is_rejected(self):
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        root = Path(tmp)
        target = root / 'outside'
        target.mkdir()
        (target / 'index').write_bytes(b'\0')
        (root / '.git').symlink_to(target, target_is_directory=True)
        (root / 'README.md').write_text('ok\n', encoding='utf-8')
        self.assertEqual(project_tree_problem(root), 'symlink: .git')


for name, func in list(globals().items()):
    if name.startswith('test_'):
        setattr(CliTests, name, func)
