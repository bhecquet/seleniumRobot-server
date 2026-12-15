'''
Created on 26 juil. 2017

@author: worm
'''
from django.core.files.images import ImageFile
from django.urls.base import reverse
from django.contrib.auth.models import Permission
from django.db.models import Q
from django.test.client import Client

from snapshotServer.controllers.diff_computer import DiffComputer
from snapshotServer.models import Snapshot, ExcludeZone, TestCase, TestStep, TestSession, TestCaseInSession, StepResult
from snapshotServer.tests import SnapshotTestCase
from variableServer.models import Application, TestEnvironment as TestEnvironmentV


class TestPictureView(SnapshotTestCase):


    fixtures = ['test_picture_view.yaml']


    def setUp(self):

        # be sure permission for application / environment is created
        Application.objects.get(pk=1).save()
        Application.objects.get(pk=2).save()
        TestEnvironmentV.objects.get(pk=1).save()
        TestEnvironmentV.objects.get(pk=2).save()

        # prepare data
        self.testCase = TestCase.objects.get(id=1)
        self.initial_ref_snapshot = Snapshot.objects.get(id=1)

        # session1 and its test case / step result (same version / environment / browser as the initial reference)
        self.session1 = TestSession.objects.get(pk=20)
        self.tcs1 = TestCaseInSession.objects.get(pk=20)
        self.sr1 = StepResult.objects.get(pk=20)

        # an other session sharing the same characteristics as session1
        self.session_same_env = TestSession.objects.get(pk=21)
        self.tcs_same_env = TestCaseInSession.objects.get(pk=21)
        self.step_result_same_env = StepResult.objects.get(pk=21)

        # session with other env (AUT instead of DEV), other characteristics remain the same as session1
        self.step_result_other_env = StepResult.objects.get(pk=11)

        self.step_result_previous_version = StepResult.objects.get(pk=12)
        self.step_result_next_version = StepResult.objects.get(pk=13)


    def test_pictures_security_not_authenticated(self):
        """
        Check that with security enabled, we cannot access view without authentication
        """
        response = Client().get(reverse('pictureView', kwargs={'test_case_in_session_id': 100, 'test_step_id': 1}))

        # check we are redirected to login
        self.assertEqual(302, response.status_code)
        self.assertEqual("/accounts/login/?next=/snapshot/compare/picture/100/1/", response.url)

    def test_pictures_security_authenticated_no_permission_on_application(self):
        """
        Check that with
        - no permission on requested application
        We cannot view result => error page displayed
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp2')))
        response = client.get(reverse('pictureView', kwargs={'test_case_in_session_id': 100, 'test_step_id': 1}))

        # check we have no permission to view the report
        self.assertEqual(403, response.status_code)

    def test_pictures_security_authenticated_no_permission(self):
        """
        Check that with
        - no permission
        We cannot view result => error page displayed
        """

        user, client = self._create_and_authenticate_user_without_permissions()
        response = client.get(reverse('pictureView', kwargs={'test_case_in_session_id': 100, 'test_step_id': 1}))

        # check we have no permission to view the report
        self.assertEqual(403, response.status_code)


    def test_pictures_security_authenticated_with_permission_on_application(self):
        """
        Check that with
        - permission on requested application
        We can view result
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))
        response = client.get(reverse('pictureView', kwargs={'test_case_in_session_id': 100, 'test_step_id': 1}))

        # check we have no permission to view the report
        self.assertEqual(200, response.status_code)


    def test_pictures_security_authenticated_with_permission_on_environment(self):
        """
        Check that with
        - permission on requested environment
        We can view result
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_environment_DEV')))
        response = client.get(reverse('pictureView', kwargs={'test_case_in_session_id': 100, 'test_step_id': 1}))

        # check we have no permission to view the report
        self.assertEqual(200, response.status_code)


    def test_pictures_security_authenticated_with_permission_on_other_environment(self):
        """
        Check that with
        - permission on requested environment
        We can view result
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_environment_PROD')))
        response = client.get(reverse('pictureView', kwargs={'test_case_in_session_id': 100, 'test_step_id': 1}))

        # check we have no permission to view the report
        self.assertEqual(403, response.status_code)


    def test_pictures_security_authenticated_with_permission_object_not_found(self):
        """
        Check that with
        - permission on requested application
        We get 403 because neither target can be resolved
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))
        response = client.get(reverse('pictureView', kwargs={'test_case_in_session_id': 147, 'test_step_id': 1}))

        # check we have no permission to view the report
        self.assertEqual(403, response.status_code)


    def test_pictures_exist(self):
        """
        Check that reference and snapshot are found and correct
        With this Test Step, reference should be found (snapshot.id = 2)
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        response = client.get(reverse('pictureView', kwargs={'test_case_in_session_id': 100, 'test_step_id': 1}))
        self.assertIsNotNone(response.context['captureList'][0]['reference'])
        self.assertIsNotNone(response.context['captureList'][0]['stepSnapshot'])

        self.assertIsNone(response.context['captureList'][0]['reference'].refSnapshot)
        self.assertIsNotNone(response.context['captureList'][0]['stepSnapshot'].refSnapshot)

        # we should get the page, and exclude zones should be editable
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['editable'])
        self.assertTrue(response.context['enable'])
        self.assertEqual(response.context['testStepName'], "Step 1")


    def test_pictures_exist_no_header(self):
        """
        Check its possible to call picture view from TestResultView, where we do not need step name
        With this Test Step, reference should be found (snapshot.id = 2)
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        response = client.get(
            reverse('pictureViewNoHeader', kwargs={'test_case_in_session_id': 100, 'test_step_id': 1}))
        self.assertIsNotNone(response.context['captureList'][0]['reference'])
        self.assertIsNotNone(response.context['captureList'][0]['stepSnapshot'])

        self.assertIsNone(response.context['captureList'][0]['reference'].refSnapshot)
        self.assertIsNotNone(response.context['captureList'][0]['stepSnapshot'].refSnapshot)

        # we should get the page, and exclude zones should be editable
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['editable'])
        self.assertTrue(response.context['enable'])
        self.assertEqual(response.context['testStepName'], "Snapshot comparison")


    def test_no_pictures_exist_no_header(self):
        """
        Check that when no picture exists for comparison, 'enable' should be set to false so that it's not displayed in test report
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        response = client.get(
            reverse('pictureViewNoHeader', kwargs={'test_case_in_session_id': 100, 'test_step_id': 2}))
        self.assertEqual(len(response.context['captureList']), 0)

        # we should get the page, and exclude zones should be editable
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['editable'])
        self.assertFalse(response.context['enable'])
        self.assertEqual(response.context['testStepName'], "Snapshot comparison")


    def test_snapshot_dont_exist(self):
        """
        Check that no error is raised when one of step / test case / session does not exist
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        response = client.get(reverse('pictureView', kwargs={'test_case_in_session_id': 1, 'test_step_id': 2}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['captureList']), 0, "No picture should be returned")


    def test_make_new_ref(self):
        """
        From a picture which is not a reference (snapshot_future_ref_same_env), make it a new ref
        'snapshot_same_env' should then have 'snapshot_future_ref_same_env' as reference because it has a higher id than 'initial_ref_snapshot' and same name / browser / environment / version
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        with open("snapshotServer/tests/data/test_Image1.png", 'rb') as imgFile:
            img = ImageFile(imgFile)

            snapshot_future_ref_same_env = Snapshot(stepResult=self.sr1, refSnapshot=self.initial_ref_snapshot,
                                                    pixelsDiff=None)
            snapshot_future_ref_same_env.save()
            snapshot_future_ref_same_env.image.save("img", img)
            snapshot_future_ref_same_env.save()

            exclusion1 = ExcludeZone(x=0, y=0, width=10, height=10, snapshot=self.initial_ref_snapshot)
            exclusion1.save()
            exclusion2 = ExcludeZone(x=10, y=10, width=10, height=10, snapshot=self.initial_ref_snapshot)
            exclusion2.save()
            self.assertEqual(len(ExcludeZone.objects.filter(snapshot=self.initial_ref_snapshot)), 2)
            self.assertEqual(len(ExcludeZone.objects.filter(snapshot=snapshot_future_ref_same_env)), 0)

            snapshot_same_env = Snapshot(stepResult=self.step_result_same_env, refSnapshot=self.initial_ref_snapshot,
                                         pixelsDiff=None)
            snapshot_same_env.save()
            snapshot_same_env.image.save("img", img)
            snapshot_same_env.save()

            response = client.get(reverse('pictureView', kwargs={'test_case_in_session_id': self.tcs1.id,
                                                                      'test_step_id': 1}) + "?makeRef=True&snapshotId=" + str(
                snapshot_future_ref_same_env.id))

            # check display
            self.assertIsNone(response.context['captureList'][0]['reference'],
                              "new reference should be the snapshot itself")
            self.assertIsNone(response.context['captureList'][0]['stepSnapshot'].refSnapshot,
                              "new reference should be the snapshot itself")
            self.assertIsNone(response.context['captureList'][0]['stepSnapshot'].pixelsDiff)
            self.assertFalse(response.context['captureList'][0]['stepSnapshot'].tooManyDiffs)
            DiffComputer.stopThread()

            # check snapshot_same_env ref as been changed
            self.assertEqual(Snapshot.objects.get(id=snapshot_same_env.id).refSnapshot, snapshot_future_ref_same_env,
                             "ref snapshot for snapshot_same_env should have changed to snapshot_future_ref_same_env")
            self.assertEqual(Snapshot.objects.get(id=2).refSnapshot, self.initial_ref_snapshot,
                             "snapshot previous to snapshot_future_ref_same_env should not have change")

            # check 'initial_ref_snapshot' has kept its references
            self.assertEqual(len(ExcludeZone.objects.filter(snapshot=self.initial_ref_snapshot)), 2)

            # check new ref 'snapshot_future_ref_same_env' has got a copy of the exclusion zones
            self.assertEqual(len(ExcludeZone.objects.filter(snapshot=snapshot_future_ref_same_env)), 2)


    def test_make_new_ref_diff_image(self):
        """
        Compare 2 pictures (force computation to be sure we have diff data)
        Check we get the diff percentage
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        with open("snapshotServer/tests/data/test_Image1.png", 'rb') as imgFile:
            with open("snapshotServer/tests/data/test_Image1Mod.png", 'rb') as img_file_mod:
                img = ImageFile(imgFile)
                img_mod = ImageFile(img_file_mod)

                snapshot_future_ref_same_env = Snapshot(stepResult=self.sr1, refSnapshot=self.initial_ref_snapshot,
                                                        pixelsDiff=None)
                snapshot_future_ref_same_env.save()
                snapshot_future_ref_same_env.image.save("img", img)
                snapshot_future_ref_same_env.save()

                exclusion1 = ExcludeZone(x=0, y=0, width=10, height=10, snapshot=self.initial_ref_snapshot)
                exclusion1.save()
                exclusion2 = ExcludeZone(x=10, y=10, width=10, height=10, snapshot=self.initial_ref_snapshot)
                exclusion2.save()
                self.assertEqual(len(ExcludeZone.objects.filter(snapshot=self.initial_ref_snapshot)), 2)
                self.assertEqual(len(ExcludeZone.objects.filter(snapshot=snapshot_future_ref_same_env)), 0)

                snapshot_same_env = Snapshot(stepResult=self.step_result_same_env, refSnapshot=self.initial_ref_snapshot,
                                             pixelsDiff=None)
                snapshot_same_env.save()
                snapshot_same_env.image.save("img", img_mod)
                snapshot_same_env.save()

                # force computing
                client.get(reverse('pictureView', kwargs={'test_case_in_session_id': self.tcs1.id,
                                                               'test_step_id': 1}) + "?makeRef=True&snapshotId=" + str(
                    snapshot_future_ref_same_env.id))

                DiffComputer.stopThread()

                # ask for the step snapshot and look for data
                response = client.get(reverse('pictureView', kwargs={'test_case_in_session_id': self.tcs_same_env.id,
                                                                          'test_step_id': 1}) + "?snapshotId=" + str(
                    snapshot_same_env.id))
                self.assertIsNotNone(response.context['captureList'][0]['stepSnapshot'].pixelsDiff)
                self.assertTrue(response.context['captureList'][0]['diffPercentage'] > 0.079)


    def test_multiple_snapshots_per_step(self):
        """
        Test that all snapshots are returned when there are multiple in one test
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        with open("snapshotServer/tests/data/test_Image1.png", 'rb') as imgFile:
            img = ImageFile(imgFile)

            snapshot_ref_same_env = Snapshot(stepResult=self.sr1, refSnapshot=self.initial_ref_snapshot, pixelsDiff=None,
                                             name='cap1')
            snapshot_ref_same_env.save()
            snapshot_ref_same_env.image.save("img", img)
            snapshot_ref_same_env.save()

            snapshot_same_env = Snapshot(stepResult=self.sr1, refSnapshot=self.initial_ref_snapshot, pixelsDiff=None,
                                         name='cap2')
            snapshot_same_env.save()
            snapshot_same_env.image.save("img", img)
            snapshot_same_env.save()

            response = client.get(
                reverse('pictureView', kwargs={'test_case_in_session_id': self.tcs1.id, 'test_step_id': 1}))
            self.assertEqual(len(response.context['captureList']), 2, "2 snapshots should be returned")
            self.assertEqual(response.context['captureList'][0]['name'], 'cap1')
            self.assertEqual(response.context['captureList'][1]['name'], 'cap2')


    def test_make_ref_when_already_ref(self):
        """
        From a picture which is a reference, send makeRef=True. Nothing should happen

        We use
        -   model: snapshotServer.testcaseinsession
            pk: 3
            fields:
                testCase: 3
                session: 4
                testSteps: [1]
        -   model: snapshotServer.stepresult
            pk: 3
            fields:
                step: 1
                testCase: 3
                result: true
        -   model: snapshotServer.snapshot
            pk: 3
            fields:
                stepResult: 3
                image: documents/test_Image1.png

        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        response = client.get(
            reverse('pictureView', kwargs={'test_case_in_session_id': 3, 'test_step_id': 1}) + "?makeRef=True&snapshotId=3")

        # check display
        self.assertIsNone(response.context['captureList'][0]['reference'], "picture is still a reference")
        self.assertIsNone(response.context['captureList'][0]['stepSnapshot'].refSnapshot,
                          "new reference should be the snapshot itself")
        self.assertIsNone(response.context['captureList'][0]['stepSnapshot'].pixelsDiff, "no diff as we have a reference")


    def test_remove_very_first_ref(self):
        """
        From a picture which is the first reference for a testCase/testStep couple, try to remove the reference
        It should not be possible

        We use
        -   model: snapshotServer.testcaseinsession
            pk: 3
            fields:
                testCase: 3
                session: 4
                testSteps: [1]
        -   model: snapshotServer.stepresult
            pk: 3
            fields:
                step: 1
                testCase: 3
                result: true
        -   model: snapshotServer.snapshot
            pk: 3
            fields:
                stepResult: 3
                image: documents/test_Image1.png
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        response = client.get(reverse('pictureView', kwargs={'test_case_in_session_id': 3,
                                                                  'test_step_id': 1}) + "?makeRef=False&snapshotId=3")

        # check display
        self.assertIsNone(response.context['captureList'][0]['reference'], "picture is still a reference")
        self.assertIsNone(response.context['captureList'][0]['stepSnapshot'].refSnapshot,
                          "new reference should be the snapshot itself")
        self.assertIsNone(response.context['captureList'][0]['stepSnapshot'].pixelsDiff, "no diff as we have a reference")
        DiffComputer.stopThread()


    def test_remove_ref_when_not_ref(self):
        """
        From a picture which is not a reference, send makeRef=False. Nothing should happen

        -   model: snapshotServer.testcaseinsession
            pk: 4
            fields:
                testCase: 3
                session: 5
                testSteps: [1]
        -   model: snapshotServer.stepresult
            pk: 4
            fields:
                step: 1
                testCase: 4
                result: true
        -   model: snapshotServer.snapshot
            pk: 4
            fields:
                stepResult: 4
                image: documents/test_Image1Mod.png
                refSnapshot: 3
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        response = client.get(reverse('pictureView', kwargs={'test_case_in_session_id': 4,
                                                                  'test_step_id': 1}) + "?makeRef=False&snapshotId=4")

        # check display
        self.assertIsNotNone(response.context['captureList'][0]['reference'], "picture is still not a reference")
        self.assertIsNotNone(response.context['captureList'][0]['stepSnapshot'].refSnapshot, "there is still a reference")


    def test_remove_ref(self):
        """
        From a picture which is a reference (snapshot_ref_same_env), remove the reference flag. Next snapshots (snapshot_same_env) should then refere to the last
        reference available (initial_ref_snapshot)
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        with open("snapshotServer/tests/data/test_Image1.png", 'rb') as imgFile:
            img = ImageFile(imgFile)

            snapshot_ref_same_env = Snapshot(stepResult=self.sr1, refSnapshot=None, pixelsDiff=None)
            snapshot_ref_same_env.save()
            snapshot_ref_same_env.image.save("img", img)
            snapshot_ref_same_env.save()

            snapshot_same_env = Snapshot(stepResult=self.step_result_same_env, refSnapshot=snapshot_ref_same_env,
                                         pixelsDiff=None)
            snapshot_same_env.save()
            snapshot_same_env.image.save("img", img)
            snapshot_same_env.save()

            response = client.get(reverse('pictureView', kwargs={'test_case_in_session_id': self.tcs1.id,
                                                                      'test_step_id': 1}) + "?makeRef=False&snapshotId=" + str(
                snapshot_ref_same_env.id))

            # check display
            self.assertEqual(response.context['captureList'][0]['reference'], self.initial_ref_snapshot,
                             "new reference should be the first snapshot")
            self.assertEqual(response.context['captureList'][0]['stepSnapshot'].refSnapshot, self.initial_ref_snapshot,
                             "new reference should be the first snapshot")
            self.assertIsNotNone(response.context['captureList'][0]['stepSnapshot'].pixelsDiff)
            self.assertEqual(response.context['captureList'][0]['diffPercentage'], 0.0)
            DiffComputer.stopThread()

            # check snapshot_same_env ref as been changed
            self.assertEqual(Snapshot.objects.get(id=snapshot_same_env.id).refSnapshot, self.initial_ref_snapshot,
                             "ref snapshot for snapshot_same_env should have changed to first snapshot")


    def test_remove_ref_with_different_env(self):
        """
        Test the case where we remove a ref a we want to make sure that the new reference is searched with the same environment
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        with open("snapshotServer/tests/data/test_Image1.png", 'rb') as imgFile:
            img = ImageFile(imgFile)

            # snapshot associated to same version, same test case, but other environment as 'initial_ref_snapshot'
            snapshot_other_env = Snapshot(stepResult=self.step_result_other_env, refSnapshot=None, pixelsDiff=None)
            snapshot_other_env.save()
            snapshot_other_env.image.save("img", img)
            snapshot_other_env.save()

            # reference snapshot associated to same version / test case / environment / browser as 'initial_ref_snapshot'
            snapshot_ref_same_env = Snapshot(stepResult=self.sr1, refSnapshot=None, pixelsDiff=None)
            snapshot_ref_same_env.save()
            snapshot_ref_same_env.image.save("img", img)
            snapshot_ref_same_env.save()

            # snapshot associated to same version / test case / environment / browser as 'snapshot_ref_same_env'
            snapshot_same_env = Snapshot(stepResult=self.step_result_same_env, refSnapshot=snapshot_ref_same_env,
                                         pixelsDiff=None)
            snapshot_same_env.save()
            snapshot_same_env.image.save("img", img)
            snapshot_same_env.save()

            response = client.get(reverse('pictureView', kwargs={'test_case_in_session_id': self.tcs1.id,
                                                                      'test_step_id': 1}) + "?makeRef=False&snapshotId=" + str(
                snapshot_ref_same_env.id))

            # check display
            self.assertEqual(response.context['captureList'][0]['reference'], self.initial_ref_snapshot,
                             "new reference should be the first snapshot")
            self.assertEqual(response.context['captureList'][0]['stepSnapshot'].refSnapshot, self.initial_ref_snapshot,
                             "new reference should be the first snapshot")
            self.assertIsNotNone(response.context['captureList'][0]['stepSnapshot'].pixelsDiff)
            DiffComputer.stopThread()

            # check 'snapshot_same_env' ref has been changed and its reference snapshot is 'initial_ref_snapshot' becaus it's the same environment / test case / version
            self.assertEqual(Snapshot.objects.get(id=snapshot_same_env.id).refSnapshot, self.initial_ref_snapshot,
                             "ref snapshot for 'snapshot_same_env' should have changed to first snapshot")


    def test_remove_ref_with_different_browser(self):
        """
        Test the case where we remove a ref a we want to make sure that the new reference is searched with the same browser
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        with open("snapshotServer/tests/data/test_Image1.png", 'rb') as imgFile:
            img = ImageFile(imgFile)

            # snapshot associated to same version, same test case, but other environment as 'initial_ref_snapshot'
            snapshot_other_browser = Snapshot(stepResult=self.step_result_other_env, refSnapshot=None, pixelsDiff=None)
            snapshot_other_browser.save()
            snapshot_other_browser.image.save("img", img)
            snapshot_other_browser.save()

            # reference snapshot associated to same version / test case / environment / browser as 'initial_ref_snapshot'
            snapshot_ref_same_env = Snapshot(stepResult=self.sr1, refSnapshot=None, pixelsDiff=None)
            snapshot_ref_same_env.save()
            snapshot_ref_same_env.image.save("img", img)
            snapshot_ref_same_env.save()

            # snapshot associated to same version / test case / environment / browser as 'snapshot_ref_same_env'
            snapshot_same_env = Snapshot(stepResult=self.step_result_same_env, refSnapshot=snapshot_ref_same_env,
                                         pixelsDiff=None)
            snapshot_same_env.save()
            snapshot_same_env.image.save("img", img)
            snapshot_same_env.save()

            response = client.get(reverse('pictureView', kwargs={'test_case_in_session_id': self.tcs1.id,
                                                                      'test_step_id': 1}) + "?makeRef=False&snapshotId=" + str(
                snapshot_ref_same_env.id))

            # check display
            self.assertEqual(response.context['captureList'][0]['reference'], self.initial_ref_snapshot,
                             "new reference should be the first snapshot")
            self.assertEqual(response.context['captureList'][0]['stepSnapshot'].refSnapshot, self.initial_ref_snapshot,
                             "new reference should be the first snapshot")
            self.assertIsNotNone(response.context['captureList'][0]['stepSnapshot'].pixelsDiff)
            DiffComputer.stopThread()

            # check 'snapshot_same_env' ref has been changed and its reference snapshot is 'initial_ref_snapshot' becaus it's the same environment / test case / version
            self.assertEqual(Snapshot.objects.get(id=snapshot_same_env.id).refSnapshot, self.initial_ref_snapshot,
                             "ref snapshot for 'snapshot_same_env' should have changed to first snapshot, not 'snapshot_other_browser'")


    def test_remove_ref_with_reference_in_previous_version(self):
        """
        Test the case where we remove a ref and no reference exist for the current version
        We want to make sure that the new reference is searched within previous versions
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        with open("snapshotServer/tests/data/test_Image1.png", 'rb') as imgFile:
            img = ImageFile(imgFile)

            # move test sessions 1 & 2 from their environment so that Snapshots 1 and 2 are not found
            TestSession.objects.filter(pk__in=[1, 2]).update(environment=2)

            # snapshot associated to same version, same test case, but other environment as 'initial_ref_snapshot'
            snapshot_previous_version = Snapshot(stepResult=self.step_result_previous_version, refSnapshot=None, pixelsDiff=None)
            snapshot_previous_version.save()
            snapshot_previous_version.image.save("img", img)
            snapshot_previous_version.save()

            # reference snapshot associated to same version / test case / environment / browser as 'initial_ref_snapshot'
            snapshot_ref_same_version = Snapshot(stepResult=self.sr1, refSnapshot=None, pixelsDiff=None)
            snapshot_ref_same_version.save()
            snapshot_ref_same_version.image.save("img", img)
            snapshot_ref_same_version.save()

            # snapshot associated to same version / test case / environment / browser as 'snapshot_ref_same_version'
            snapshot_same_version = Snapshot(stepResult=self.step_result_same_env, refSnapshot=snapshot_ref_same_version,
                                         pixelsDiff=None)
            snapshot_same_version.save()
            snapshot_same_version.image.save("img", img)
            snapshot_same_version.save()

            response = client.get(reverse('pictureView', kwargs={'test_case_in_session_id': self.tcs1.id,
                                                                 'test_step_id': 1}) + "?makeRef=False&snapshotId=" + str(
                snapshot_ref_same_version.id))

            # check display
            self.assertEqual(response.context['captureList'][0]['reference'], snapshot_previous_version,
                             "new reference should be snapshot of the first version")
            self.assertEqual(response.context['captureList'][0]['stepSnapshot'].refSnapshot, snapshot_previous_version,
                             "new reference should be snapshot of the first version")
            self.assertIsNotNone(response.context['captureList'][0]['stepSnapshot'].pixelsDiff)
            DiffComputer.stopThread()

            # check 'snapshot_same_version' ref has been changed and its reference snapshot is 'snapshot_previous_version' because it's the same environment / test case / version
            self.assertEqual(Snapshot.objects.get(id=snapshot_same_version.id).refSnapshot, snapshot_previous_version,
                             "ref snapshot for 'snapshot_same_version' should have changed to snapshot of the first version")


    def test_remove_ref_with_reference_in_next_version(self):
        """
        Test the case where we remove a ref and no reference exist for the current version
        We want to make sure that the new reference is not searched within next versions
        Reference cannot be removed
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        with open("snapshotServer/tests/data/test_Image1.png", 'rb') as imgFile:
            img = ImageFile(imgFile)

            # move test sessions 1 & 2 from their environment so that Snapshots 1 and 2 are not found
            TestSession.objects.filter(pk__in=[1, 2]).update(environment=2)

            # snapshot associated to same version, same test case, but other environment as 'initial_ref_snapshot'
            snapshot_previous_version = Snapshot(stepResult=self.step_result_next_version, refSnapshot=None, pixelsDiff=None)
            snapshot_previous_version.save()
            snapshot_previous_version.image.save("img", img)
            snapshot_previous_version.save()

            # reference snapshot associated to same version / test case / environment / browser as 'initial_ref_snapshot'
            snapshot_ref_same_version = Snapshot(stepResult=self.sr1, refSnapshot=None, pixelsDiff=None)
            snapshot_ref_same_version.save()
            snapshot_ref_same_version.image.save("img", img)
            snapshot_ref_same_version.save()

            # snapshot associated to same version / test case / environment / browser as 'snapshot_ref_same_version'
            snapshot_same_version = Snapshot(stepResult=self.step_result_same_env, refSnapshot=snapshot_ref_same_version,
                                         pixelsDiff=None)
            snapshot_same_version.save()
            snapshot_same_version.image.save("img", img)
            snapshot_same_version.save()

            response = client.get(reverse('pictureView', kwargs={'test_case_in_session_id': self.tcs1.id,
                                                                 'test_step_id': 1}) + "?makeRef=False&snapshotId=" + str(
                snapshot_ref_same_version.id))

            # check display
            self.assertIsNone(response.context['captureList'][0]['reference'],
                             "There is no new reference")
            self.assertIsNone(response.context['captureList'][0]['stepSnapshot'].refSnapshot,
                             "new reference is the snapshot itself")
            self.assertIsNone(response.context['captureList'][0]['stepSnapshot'].pixelsDiff)
            DiffComputer.stopThread()

            # check 'snapshot_same_version' ref has NOT been changed and its reference snapshot is 'snapshot_previous_version' because it's the same environment / test case / version
            self.assertEqual(Snapshot.objects.get(id=snapshot_same_version.id).refSnapshot, snapshot_ref_same_version,
                             "ref snapshot for 'snapshot_same_version' should not have changed")

