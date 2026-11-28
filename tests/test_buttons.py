"""Button requests, bounded SSH protocol, offline navigation, and native views."""

import ast
import base64
import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from receiver import buttons, control, receive
from toronto_postcard import button_worker, controls, publisher, sources, transport
from toronto_postcard.configuration import validate_config
from toronto_postcard.model import Event
from toronto_postcard.render import Canvas, font, render, render_status, render_tomorrow

ROOT = Path(__file__).resolve().parents[1]
ZONE = ZoneInfo('America/Toronto')
NOW = datetime(2026, 10, 17, 9, tzinfo=ZONE)


def png(image=None):
    stream = io.BytesIO()
    (image or render(NOW, [], None)).save(stream, format='PNG')
    return stream.getvalue()


def bundle(now=NOW):
    payload = base64.b64encode(png()).decode()
    return {'operation': 'publish', 'date': now.date().isoformat(), 'generated_at': now.isoformat(),
            'info': {'timezone': 'America/Toronto', 'calendar': 'live', 'tomorrow_calendar': 'live',
                     'weather': 'live', 'calendar_fetched_at': now.isoformat(),
                     'tomorrow_fetched_at': now.isoformat(), 'weather_fetched_at': now.isoformat(),
                     'publish_interval_seconds': 1800}, 'images': {'today': payload, 'tomorrow': payload}}


def target():
    return {'name': 'test-screen', 'host': 'synthetic.invalid', 'user': 'pi',
            'identity_file': '.secrets/display', 'known_hosts_file': '.secrets/hosts',
            'buttons_enabled': True, 'control_identity_file': '.secrets/control'}


class NativeViewTests(unittest.TestCase):
    def capture(self, draw, *args, **kwargs):
        calls = []
        original = Canvas.text
        def text(canvas, x, y, value, size=18, family='sans', color=0, width=None):
            calls.append((x, y, value, size, family, width))
            return original(canvas, x, y, value, size, family, color, width)
        with patch.object(Canvas, 'text', new=text):
            image = draw(*args, **kwargs)
        receive.validate(png(image))
        return calls

    def test_tomorrow_uses_next_local_day_and_preserves_all_events(self):
        now = NOW.replace(hour=23, minute=59)
        day = now + timedelta(days=1)
        events = [Event('all'+str(i), 'All day '+str(i), day.replace(hour=0),
                        day.replace(hour=0)+timedelta(days=1), True) for i in range(4)]
        events += [Event(str(i), 'A long event title with full context ' * 3,
                         day.replace(hour=i), day.replace(hour=i)+timedelta(hours=1),
                         location='A place with an exceptionally long location name') for i in range(7, 13)]
        calls = self.capture(render_tomorrow, now, events, 'cached', now-timedelta(hours=1))
        values = [c[2] for c in calls]
        self.assertIn('Sunday · 18 October 2026', values)
        self.assertIn('+2 all-day events', values)
        self.assertIn('+2 more', values)
        self.assertIn('Calendar cached', values)
        self.assertIn('Last refresh 17 Oct 2026, 22:59', values)
        self.assertFalse(any('NOW' in v or 'NEXT UP' in v for v in values))
        title_lines = [c for c in calls if c[4]=='bold' and c[3]==18]
        for a,b in zip(title_lines[::2],title_lines[1::2]):
            self.assertGreaterEqual(b[1]-a[1],21)

    def test_no_events_and_failed_calendar_are_distinct(self):
        empty = [c[2] for c in self.capture(render_tomorrow, NOW, [])]
        failed = [c[2] for c in self.capture(render_tomorrow, NOW, [], 'unavailable')]
        self.assertIn('No events scheduled', empty)
        self.assertIn('Calendar unavailable', failed)
        self.assertNotIn('No events scheduled', failed)

    def test_status_uses_actual_fetch_and_postcard_times_and_handles_offline(self):
        info = bundle()['info']
        info['calendar'] = 'cached'
        old = NOW - timedelta(days=1)
        info['calendar_fetched_at'] = old.isoformat()
        for seen, expected in ((NOW,'Reachable'),(NOW-timedelta(seconds=61),'Unavailable'),(None,'Unavailable')):
            values = [c[2] for c in self.capture(render_status,NOW,info,old,seen)]
            self.assertIn(expected,values)
            self.assertIn('16 October 2026',values)
            self.assertIn('Cached · 16 Oct, 09:00',values)

    def test_tomorrow_cache_and_dst_use_real_fetch_time(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            (state/'feed').write_text('https://synthetic.invalid/private')
            config = {'timezone':'America/Toronto','calendar_feeds':[{'url_file':'feed'}]}
            payload = b'BEGIN:VCALENDAR\r\nVERSION:2.0\r\nEND:VCALENDAR\r\n'
            now = datetime(2026,10,31,23,30,tzinfo=ZONE)
            shared = {}
            with patch.object(sources,'get_https',return_value=payload) as fetch:
                sources.load_calendar(config,state,state,now,payloads=shared)
                sources.load_calendar(config,state,state,now,day=now.date()+timedelta(days=1),payloads=shared)
            self.assertEqual(fetch.call_count,1)
            saved = json.loads((state/'calendar-tomorrow.json').read_text())
            self.assertEqual(saved['date'],'2026-11-01')
            self.assertEqual(saved['fetched_at'],now.isoformat())
            with patch.object(sources,'get_https',side_effect=OSError):
                self.assertEqual(sources.load_calendar(config,state,state,now,day=now.date()+timedelta(days=1))[1],'cached')
                later = now+timedelta(days=1)
                self.assertEqual(sources.load_calendar(config,state,state,later,day=later.date()+timedelta(days=1))[1],'unavailable')


class PiControlTests(unittest.TestCase):
    def test_only_current_nonce_is_acknowledged_and_latest_press_wins(self):
        with tempfile.TemporaryDirectory() as directory:
            state=Path(directory)
            first=buttons.record_button(state,'refresh',NOW.timestamp())
            latest=buttons.record_button(state,'tomorrow',NOW.timestamp()+1)
            reply=control.handle({'operation':'poll','ack_id':first['id']},state,NOW.timestamp()+2)
            self.assertEqual(reply['request'],latest)
            self.assertEqual(json.loads((state/'button-view.json').read_text())['view'],'tomorrow')
            controls.validate_reply(json.dumps(reply).encode(),NOW.timestamp()+2)
            self.assertIsNone(control.handle({'operation':'poll','ack_id':latest['id']},state,NOW.timestamp()+3)['request'])

    def test_cache_upload_is_atomic_and_retains_only_one_previous_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            state=Path(directory)
            first=control.handle(bundle(),state,NOW.timestamp())
            bad=bundle();bad['images']['tomorrow']=base64.b64encode(b'not a PNG').decode()
            with self.assertRaises(ValueError):control.handle(bad,state,NOW.timestamp())
            self.assertEqual(json.loads((state/'button-bundle.json').read_text())['id'],first['bundle_id'])
            control.handle(bundle(),state,NOW.timestamp())
            control.handle(bundle(),state,NOW.timestamp())
            self.assertEqual(len(list((state/'button-images').iterdir())),2)

    def test_navigation_works_offline_cooldown_queues_and_fresh_request_waits(self):
        with tempfile.TemporaryDirectory() as directory:
            state=Path(directory)
            control.handle(bundle(),state,NOW.timestamp())
            calls=[]
            def display(payload):
                calls.append(payload)
                result={'status':'displayed','sha256':hashlib.sha256(payload).hexdigest(),'completed_at':NOW.isoformat()}
                (state/'last-display.json').write_text(json.dumps(result))
                return result
            buttons.record_button(state,'tomorrow',NOW.timestamp())
            self.assertEqual(buttons.tick(state,NOW.timestamp()+90,display)['status'],'displayed')
            self.assertEqual(buttons.tick(state,NOW.timestamp()+91,display)['status'],'unchanged')
            buttons.record_button(state,'today',NOW.timestamp()+92)
            self.assertEqual(buttons.tick(state,NOW.timestamp()+93,lambda p:{'status':'cooldown'})['status'],'cooldown')
            buttons.record_button(state,'status',NOW.timestamp()+94)
            self.assertEqual(buttons.tick(state,NOW.timestamp()+95,display)['status'],'displayed')
            self.assertEqual(json.loads((state/'button-display.json').read_text())['view'],'status')
            buttons.record_button(state,'refresh',NOW.timestamp()+96)
            self.assertEqual(buttons.tick(state,NOW.timestamp()+97,display)['status'],'waiting-for-refresh')
            control.handle(bundle(NOW+timedelta(seconds=98)),state,NOW.timestamp()+98)
            self.assertEqual(buttons.tick(state,NOW.timestamp()+99,display)['status'],'displayed')
            self.assertEqual(len(calls),3)

    def test_yesterdays_cache_is_never_presented_as_todays_agenda(self):
        with tempfile.TemporaryDirectory() as directory:
            state=Path(directory)
            control.handle(bundle(),state,NOW.timestamp())
            buttons.record_button(state,'tomorrow',NOW.timestamp())
            with patch('receiver.buttons.receive') as display:
                self.assertEqual(buttons.tick(state,NOW.timestamp()+86400,display)['status'],'waiting-for-cache')
                display.assert_not_called()

    def test_press_during_hardware_refresh_is_preserved_for_next_tick(self):
        with tempfile.TemporaryDirectory() as directory:
            state=Path(directory)
            control.handle(bundle(),state,NOW.timestamp())
            buttons.record_button(state,'tomorrow',NOW.timestamp())
            def update(payload):
                buttons.record_button(state,'today',NOW.timestamp()+1)
                result={'status':'displayed','completed_at':NOW.isoformat(),'sha256':hashlib.sha256(payload).hexdigest()}
                (state/'last-display.json').write_text(json.dumps(result))
                return result
            buttons.tick(state,NOW.timestamp(),update)
            self.assertEqual(json.loads((state/'button-view.json').read_text())['view'],'today')
            self.assertEqual(json.loads((state/'button-display.json').read_text())['view'],'tomorrow')
            buttons.tick(state,NOW.timestamp()+2,lambda p:{'status':'unchanged'})
            self.assertEqual(json.loads((state/'button-display.json').read_text())['view'],'today')

    def test_status_changes_on_disconnect_without_repainting_on_every_poll(self):
        with tempfile.TemporaryDirectory() as directory:
            state=Path(directory)
            control.handle(bundle(),state,NOW.timestamp())
            buttons.record_button(state,'status',NOW.timestamp())
            calls=[]
            def update(payload):
                calls.append(payload)
                result={'status':'displayed','completed_at':NOW.isoformat(),'sha256':hashlib.sha256(payload).hexdigest()}
                (state/'last-display.json').write_text(json.dumps(result))
                return result
            buttons.tick(state,NOW.timestamp(),update)
            control.handle({'operation':'poll'},state,NOW.timestamp()+5)
            self.assertEqual(buttons.tick(state,NOW.timestamp()+6,update)['status'],'unchanged')
            buttons.tick(state,NOW.timestamp()+66,update)
            self.assertEqual(len(calls),2)

    def test_status_works_before_first_bundle_and_does_not_rewrite_postcard_timestamp(self):
        with tempfile.TemporaryDirectory() as directory:
            state=Path(directory)
            old={'completed_at':(NOW-timedelta(hours=1)).isoformat(),'sha256':'a'*64}
            (state/'last-display.json').write_text(json.dumps(old))
            buttons.record_button(state,'status',NOW.timestamp())
            buttons.tick(state,NOW.timestamp(),lambda p:{'status':'displayed','completed_at':NOW.isoformat()})
            self.assertEqual(json.loads((state/'button-postcard.json').read_text())['completed_at'],old['completed_at'])

    def test_panel_receiver_enforces_real_cooldown_for_every_button_view(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);state=root/'.state';state.mkdir()
            (state/'.last-refresh').write_text(str(NOW.timestamp()))
            control.handle(bundle(),state,NOW.timestamp())
            with patch.object(receive,'ROOT',root), patch.object(receive.Path,'home',return_value=root), \
                 patch.object(receive.time,'time',return_value=NOW.timestamp()+5):
                for index,action in enumerate(('today','tomorrow','status')):
                    buttons.record_button(state,action,NOW.timestamp()+index+1)
                    self.assertEqual(buttons.tick(state,NOW.timestamp()+5)['status'],'cooldown')
            self.assertFalse((state/'last-display.json').exists())


class ProtocolSecurityTests(unittest.TestCase):
    def test_untrusted_commands_paths_extra_fields_and_invalid_sizes_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            state=Path(directory)
            for message in ({'operation':'sh -c id'},{'operation':'poll','command':'id'},
                            {'operation':'poll','ack_id':'../../file'}, {'operation':'publish','path':'/tmp/output'}):
                with self.subTest(message=message),self.assertRaises(ValueError):control.handle(message,state,NOW.timestamp())
            for payload in (b'{"operation":"poll","operation":"publish"}', b'{"n":NaN}',b'[]',b'x'*8193):
                with self.assertRaises(ValueError):controls.decode(payload)

    def test_response_rejects_unknown_actions_expired_ids_and_nonfinite_timestamps(self):
        for action,stamp in (('shell',NOW.timestamp()),('refresh',True),('refresh',float('inf')),
                             ('refresh',NOW.timestamp()+61),('today',NOW.timestamp()-86401)):
            reply={'version':1,'status':'ok','request':{'id':'a'*32,'action':action,'created_at':stamp}}
            with self.subTest(action=action,stamp=stamp),self.assertRaises(ValueError):
                controls.validate_reply(json.dumps(reply).encode(),NOW.timestamp())

    def test_ssh_transport_stops_excess_output_and_times_out(self):
        self.assertEqual(transport.exchange([sys.executable,'-c','print("ok")'],b'').strip(),b'ok')
        with self.assertRaisesRegex(ValueError,'response too large'):
            transport.exchange([sys.executable,'-c','print("x"*100000)'],b'')
        with self.assertRaises(subprocess.TimeoutExpired):
            transport.exchange([sys.executable,'-c','import time;time.sleep(5)'],b'',timeout=0.05)

    def test_separate_key_is_required_and_pi_code_parses_as_python39(self):
        self.assertEqual(validate_config({'targets':[target()]})['targets'][0]['buttons_enabled'],True)
        for changes in ({'control_identity_file':'.secrets/display'},{'control_identity_file':''},{'buttons_enabled':'yes'}):
            with self.assertRaises(ValueError):validate_config({'targets':[dict(target(),**changes)]})
        for path in list((ROOT/'receiver').glob('*.py'))+[ROOT/'toronto_postcard'/name for name in
                ('__init__.py','controls.py','render.py','model.py','quotes.py')]+[ROOT/'scripts/install_pi_buttons.py']:
            ast.parse(path.read_text(),feature_version=(3,9))

    def test_pi_installer_preserves_display_only_key_and_blocks_reusing_it(self):
        spec=importlib.util.spec_from_file_location('button_installer',ROOT/'scripts/install_pi_buttons.py')
        installer=importlib.util.module_from_spec(spec);spec.loader.exec_module(installer)
        existing='restrict,command="receive-image" ssh-ed25519 OLDKEY display-only\n'
        result=installer.authorized_keys(existing,'ssh-ed25519 NEWKEY','/usr/bin/python3 /home/pi/app/receiver/control.py')
        self.assertTrue(result.startswith(existing))
        self.assertIn('restrict,command=',result)
        with self.assertRaises(ValueError):installer.authorized_keys(existing,'ssh-ed25519 OLDKEY','control')
        unit=installer.unit(Path('/home/pi/app'),'pi',Path('/home/pi'))
        self.assertIn('User=pi',unit)
        self.assertIn('RestrictAddressFamilies=AF_UNIX',unit)
        self.assertIn('NoNewPrivileges=true',unit)


class MacWorkerTests(unittest.TestCase):
    def test_installer_adds_worker_only_for_explicitly_enabled_targets(self):
        spec=importlib.util.spec_from_file_location('button_mac_installer',ROOT/'scripts/install_mac.py')
        installer=importlib.util.module_from_spec(spec);spec.loader.exec_module(installer)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);home=root/'home';(home/'Library').mkdir(parents=True)
            (root/'.venv/bin').mkdir(parents=True);(root/'.venv/bin/python').touch()
            config={'targets':[target()]};(root/'config.json').write_text(json.dumps(config))
            with patch.object(installer,'ROOT',root),patch.object(installer.Path,'home',return_value=home), \
                 patch.object(installer.subprocess,'run') as launchctl,patch('sys.stdout',new_callable=io.StringIO):
                installer.main()
                import plistlib
                job_path=home/'Library/LaunchAgents'/ (installer.BUTTON_LABEL+'.plist')
                job=plistlib.loads(job_path.read_bytes())
                self.assertTrue(job['KeepAlive'])
                self.assertNotIn('StartInterval',job)
                self.assertIn('toronto_postcard.button_worker',job['ProgramArguments'])
                config['targets'][0]['buttons_enabled']=False
                (root/'config.json').write_text(json.dumps(config))
                installer.main()
                self.assertFalse(job_path.exists())
                self.assertTrue((home/'Library/LaunchAgents'/(installer.LABEL+'.plist')).exists())

    def test_manual_refresh_is_rate_limited_across_restarts_and_preserves_new_requests(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);path=root/'config.json';path.write_text(json.dumps({'targets':[target()]}))
            def response(command,payload,**kwargs):
                return json.dumps({'version':1,'status':'ok','request':{
                    'id':'a'*32,'action':'refresh','created_at':NOW.timestamp()}}).encode()
            with patch.object(button_worker,'exchange',side_effect=response),patch.object(button_worker,'publish',return_value=1) as publish:
                button_worker.step(path,NOW.timestamp())
                button_worker.step(path,NOW.timestamp()+30)
                self.assertEqual(publish.call_count,1)
                publish.return_value=0
                button_worker.step(path,NOW.timestamp()+181)
                button_worker.step(path,NOW.timestamp()+182)
                self.assertEqual(publish.call_count,2)

    def test_navigation_requests_do_not_fetch_calendar_data(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);path=root/'config.json';path.write_text(json.dumps({'targets':[target()]}))
            for action in ('today','tomorrow','status'):
                reply={'version':1,'status':'ok','request':{'id':('a' if action=='today' else 'b' if action=='tomorrow' else 'c')*32,
                        'action':action,'created_at':NOW.timestamp()}}
                with patch.object(button_worker,'exchange',return_value=json.dumps(reply).encode()),patch.object(button_worker,'publish') as publish:
                    button_worker.step(path,NOW.timestamp())
                    publish.assert_not_called()

    def test_publisher_uses_cache_channel_only_for_enabled_button_targets(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);path=root/'config.json'
            path.write_text(json.dumps({'timezone':'America/Toronto','targets':[target()]}))
            messages=[]
            def send(command,payload,**unused):
                messages.append(json.loads(payload))
                self.assertIn(str((root/'.secrets/control').resolve()),command)
                control.handle(messages[-1],root/'pi-state')
                return json.dumps({'version':1,'status':'cached','bundle_id':'a'*32}).encode()
            with patch.object(publisher,'load_calendar',return_value=([],'unavailable')), \
                 patch.object(publisher,'load_weather',return_value=(None,'unavailable')), \
                 patch.object(publisher,'exchange',side_effect=send):
                self.assertEqual(publisher.run(path),0)
                self.assertEqual(set(messages[0]['images']),{'today','tomorrow'})
                self.assertEqual(publisher.run(path),75)


if __name__ == '__main__':
    unittest.main()
