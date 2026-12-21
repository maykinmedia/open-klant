import uuid

from django.utils.translation import gettext as _

from rest_framework import status
from structlog.testing import capture_logs
from vng_api_common.tests import get_validation_errors, reverse

from openklant.components.klantinteracties.models import (
    Actor,
    ActorKlantcontact,
    Betrokkene,
    Bijlage,
    DigitaalAdres,
    InterneTaak,
    Klantcontact,
    Onderwerpobject,
    Taakstatus,
)
from openklant.components.klantinteracties.models.tests.factories import (
    ActorFactory,
    ActorKlantcontactFactory,
    BetrokkeneFactory,
    BijlageFactory,
    DigitaalAdresFactory,
    InterneTaakFactory,
    KlantcontactFactory,
    MedewerkerFactory,
    OnderwerpobjectFactory,
    PartijFactory,
)
from openklant.components.token.tests.api_testcase import APITestCase

from .factories import (
    BetrokkeneDataFactory,
    BijlageDataFactory,
    KlantContactDataFactory,
    OnderwerpObjectDataFactory,
)


class KlantContactTests(APITestCase):
    def test_list_klantcontact(self):
        list_url = reverse("klantinteracties:klantcontact-list")
        KlantcontactFactory.create_batch(2)

        response = self.client.get(list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.json()
        self.assertEqual(len(data["results"]), 2)

        with self.subTest("test_empty_had_betrokken_actoren"):
            self.assertEqual(data["results"][0]["hadBetrokkenActoren"], [])
            self.assertEqual(data["results"][1]["hadBetrokkenActoren"], [])

    def test_list_pagination_pagesize_param(self):
        list_url = reverse("klantinteracties:klantcontact-list")
        KlantcontactFactory.create_batch(10)

        response = self.client.get(list_url, {"pageSize": 5})

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.json()
        self.assertEqual(data["count"], 10)
        self.assertEqual(len(data["results"]), 5)
        self.assertEqual(data["next"], f"http://testserver{list_url}?page=2&pageSize=5")

    def test_read_klantcontact(self):
        actor = ActorFactory.create(
            naam="Phil",
            soort_actor="medewerker",
            indicatie_actief=True,
            actoridentificator_code_objecttype="codeObjecttype",
            actoridentificator_code_soort_object_id="codeSoortObjectId",
            actoridentificator_object_id="objectId",
            actoridentificator_code_register="codeRegister",
        )
        MedewerkerFactory.create(
            actor=actor,
            functie="functie",
            emailadres="phil@bozeman.com",
            telefoonnummer="+31618234723",
        )
        klantcontact = KlantcontactFactory.create()
        ActorKlantcontactFactory.create(actor=actor, klantcontact=klantcontact)
        detail_url = reverse(
            "klantinteracties:klantcontact-detail",
            kwargs={"uuid": str(klantcontact.uuid)},
        )

        response = self.client.get(detail_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data["url"], "http://testserver" + detail_url)

        with self.subTest("test_had_betrokken_actoren"):
            data = response.json()
            self.assertEqual(
                data["hadBetrokkenActoren"],
                [
                    {
                        "uuid": str(actor.uuid),
                        "url": f"http://testserver/klantinteracties/api/v1/actoren/{str(actor.uuid)}",
                        "naam": "Phil",
                        "soortActor": "medewerker",
                        "indicatieActief": True,
                        "actoridentificator": {
                            "codeObjecttype": "codeObjecttype",
                            "codeSoortObjectId": "codeSoortObjectId",
                            "objectId": "objectId",
                            "codeRegister": "codeRegister",
                        },
                        "actorIdentificatie": {
                            "functie": "functie",
                            "emailadres": "phil@bozeman.com",
                            "telefoonnummer": "+31618234723",
                        },
                    }
                ],
            )

    def test_create_klantcontact(self):
        list_url = reverse("klantinteracties:klantcontact-list")
        data = {
            "nummer": "001234567890",
            "kanaal": "kanaal",
            "onderwerp": "onderwerp",
            "inhoud": "inhoud",
            "indicatieContactGelukt": True,
            "taal": "ndl",
            "vertrouwelijk": True,
            "plaatsgevondenOp": "2019-08-24T14:15:22Z",
        }

        response = self.client.post(list_url, data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        data = response.json()

        self.assertEqual(data["nummer"], "001234567890")
        self.assertEqual(data["kanaal"], "kanaal")
        self.assertEqual(data["onderwerp"], "onderwerp")
        self.assertEqual(data["inhoud"], "inhoud")
        self.assertEqual(data["taal"], "ndl")
        self.assertEqual(data["plaatsgevondenOp"], "2019-08-24T14:15:22Z")
        self.assertTrue(data["indicatieContactGelukt"])
        self.assertTrue(data["vertrouwelijk"])

        with self.subTest("nummer_unique_validation"):
            data["nummer"] = "001234567890"
            response = self.client.post(list_url, data)

            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            response_data = response.json()
            self.assertEqual(
                response_data["invalidParams"][0]["reason"],
                "Er bestaat al een klantcontact met eenzelfde nummer.",
            )

        with self.subTest("padding_zero"):
            data["nummer"] = "888"
            response = self.client.post(list_url, data)
            self.assertEqual(response.status_code, status.HTTP_201_CREATED)
            self.assertEqual(response.data["nummer"], "000000000888")

        with self.subTest("unique_with_padding"):
            data["nummer"] = "888"
            response = self.client.post(list_url, data)
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            error = get_validation_errors(response, "nummer")
            self.assertEqual(error["code"], "unique")
            self.assertEqual(
                error["reason"], "Er bestaat al een klantcontact met eenzelfde nummer."
            )

    def test_klantcontact_nummer(self):
        list_url = reverse("klantinteracties:klantcontact-list")
        data = {
            "nummer": "001234567890",
            "kanaal": "kanaal",
            "onderwerp": "onderwerp",
            "inhoud": "inhoud",
            "indicatieContactGelukt": True,
            "taal": "ndl",
            "vertrouwelijk": True,
            "plaatsgevondenOp": "2019-08-24T14:15:22Z",
        }
        with self.subTest("post new nummer"):
            data["nummer"] = "888888888888"
            response = self.client.post(list_url, data)
            self.assertEqual(response.status_code, status.HTTP_201_CREATED)
            self.assertEqual(response.data["nummer"], "888888888888")

        with self.subTest("validation sequence post new nummer"):
            data["nummer"] = "888888888888"
            response = self.client.post(list_url, data)
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            error = get_validation_errors(response, "nummer")
            self.assertEqual(error["code"], "unique")
            self.assertEqual(
                error["reason"], "Er bestaat al een klantcontact met eenzelfde nummer."
            )

        with self.subTest("update patch new nummer"):
            data["nummer"] = "888888888889"
            klantcontact = Klantcontact.objects.get(nummer="888888888888")
            detail_url = reverse(
                "klantinteracties:klantcontact-detail",
                kwargs={"uuid": str(klantcontact.uuid)},
            )
            response = self.client.patch(detail_url, data)
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertEqual(response.data["nummer"], "888888888889")
            self.assertFalse(
                Klantcontact.objects.filter(nummer="888888888888").exists()
            )
            self.assertTrue(Klantcontact.objects.filter(nummer="888888888889").exists())

        with self.subTest("update patch empty nummer"):
            data["nummer"] = ""
            klantcontact = Klantcontact.objects.get(nummer="888888888889")
            detail_url = reverse(
                "klantinteracties:klantcontact-detail",
                kwargs={"uuid": str(klantcontact.uuid)},
            )
            response = self.client.patch(detail_url, data)
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertEqual(response.data["nummer"], "888888888889")
            # old nummer
            self.assertTrue(Klantcontact.objects.filter(nummer="888888888889").exists())
            # check new nummer
            self.assertFalse(
                Klantcontact.objects.filter(nummer="888888888890").exists()
            )

    def test_create_klantcontact_verdere_actie_ondernomen_constraint(self):
        list_url = reverse("klantinteracties:klantcontact-list")
        data = {
            "nummer": "001234567890",
            "kanaal": "kanaal",
            "onderwerp": "onderwerp",
            "inhoud": "inhoud",
            "indicatieContactGelukt": True,
            "verdereActieOndernomen": True,
            "taal": "ndl",
            "vertrouwelijk": True,
            "plaatsgevondenOp": "2019-08-24T14:15:22Z",
        }
        response = self.client.post(list_url, data)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        error = get_validation_errors(response, "nonFieldErrors")
        self.assertEqual(error["code"], "no-further-action-when-contact-succesful")
        self.assertEqual(
            error["reason"],
            _("Als het contact gelukt is kan er geen verdere actie zijn ondernomen"),
        )

    def test_create_klantcontact_with_reverse_lookup_fields(self):
        list_url = reverse("klantinteracties:klantcontact-list")
        data = {
            "nummer": "001234567890",
            "kanaal": "kanaal",
            "onderwerp": "onderwerp",
            "inhoud": "inhoud",
            "indicatieContactGelukt": True,
            "taal": "ndl",
            "vertrouwelijk": True,
            "plaatsgevondenOp": "2019-08-24T14:15:22Z",
        }

        response = self.client.post(list_url, data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        data = response.json()

        self.assertEqual(data["nummer"], "001234567890")
        self.assertEqual(data["kanaal"], "kanaal")
        self.assertEqual(data["onderwerp"], "onderwerp")
        self.assertEqual(data["inhoud"], "inhoud")
        self.assertEqual(data["taal"], "ndl")
        self.assertEqual(data["plaatsgevondenOp"], "2019-08-24T14:15:22Z")
        self.assertTrue(data["indicatieContactGelukt"])
        self.assertTrue(data["vertrouwelijk"])

    def test_update_klantcontact(self):
        klantcontact = KlantcontactFactory.create(
            nummer="001234567890",
            kanaal="kanaal",
            onderwerp="onderwerp",
            inhoud="inhoud",
            indicatie_contact_gelukt=True,
            taal="ndl",
            vertrouwelijk=True,
            plaatsgevonden_op="2019-08-24T14:15:22Z",
        )
        detail_url = reverse(
            "klantinteracties:klantcontact-detail",
            kwargs={"uuid": str(klantcontact.uuid)},
        )
        response = self.client.get(detail_url)
        data = response.json()

        self.assertEqual(data["nummer"], "001234567890")
        self.assertEqual(data["kanaal"], "kanaal")
        self.assertEqual(data["onderwerp"], "onderwerp")
        self.assertEqual(data["inhoud"], "inhoud")
        self.assertEqual(data["taal"], "ndl")
        self.assertEqual(data["plaatsgevondenOp"], "2019-08-24T14:15:22Z")
        self.assertTrue(data["indicatieContactGelukt"])
        self.assertTrue(data["vertrouwelijk"])

        data = {
            "nummer": "007948723947",
            "kanaal": "changed",
            "onderwerp": "changed",
            "inhoud": "changed",
            "indicatieContactGelukt": False,
            "taal": "de",
            "vertrouwelijk": False,
            "plaatsgevondenOp": "2020-08-24T14:15:22Z",
        }

        response = self.client.put(detail_url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()

        self.assertEqual(data["nummer"], "007948723947")
        self.assertEqual(data["kanaal"], "changed")
        self.assertEqual(data["onderwerp"], "changed")
        self.assertEqual(data["inhoud"], "changed")
        self.assertEqual(data["taal"], "de")
        self.assertEqual(data["plaatsgevondenOp"], "2020-08-24T14:15:22Z")
        self.assertFalse(data["indicatieContactGelukt"])
        self.assertFalse(data["vertrouwelijk"])

    def test_update_klantcontact_with_reverse_lookup_fields(self):
        klantcontact = KlantcontactFactory.create(
            nummer="001234567890",
            kanaal="kanaal",
            onderwerp="onderwerp",
            inhoud="inhoud",
            indicatie_contact_gelukt=True,
            taal="ndl",
            vertrouwelijk=True,
            plaatsgevonden_op="2019-08-24T14:15:22Z",
        )

        detail_url = reverse(
            "klantinteracties:klantcontact-detail",
            kwargs={"uuid": str(klantcontact.uuid)},
        )
        response = self.client.get(detail_url)
        data = response.json()

        self.assertEqual(data["nummer"], "001234567890")
        self.assertEqual(data["kanaal"], "kanaal")
        self.assertEqual(data["onderwerp"], "onderwerp")
        self.assertEqual(data["inhoud"], "inhoud")
        self.assertEqual(data["taal"], "ndl")
        self.assertEqual(data["plaatsgevondenOp"], "2019-08-24T14:15:22Z")
        self.assertTrue(data["indicatieContactGelukt"])
        self.assertTrue(data["vertrouwelijk"])

        data = {
            "nummer": "007948723947",
            "kanaal": "changed",
            "onderwerp": "changed",
            "inhoud": "changed",
            "indicatieContactGelukt": False,
            "taal": "de",
            "vertrouwelijk": False,
            "plaatsgevondenOp": "2020-08-24T14:15:22Z",
        }

        response = self.client.put(detail_url, data)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.json()

        self.assertEqual(data["nummer"], "007948723947")
        self.assertEqual(data["kanaal"], "changed")
        self.assertEqual(data["onderwerp"], "changed")
        self.assertEqual(data["inhoud"], "changed")
        self.assertEqual(data["taal"], "de")
        self.assertEqual(data["plaatsgevondenOp"], "2020-08-24T14:15:22Z")
        self.assertFalse(data["indicatieContactGelukt"])
        self.assertFalse(data["vertrouwelijk"])

    def test_partial_update_klantcontact(self):
        actor, actor2 = ActorFactory.create_batch(2)
        klantcontact = KlantcontactFactory.create(
            nummer="001234567890",
            kanaal="kanaal",
            onderwerp="onderwerp",
            inhoud="inhoud",
            indicatie_contact_gelukt=True,
            taal="ndl",
            vertrouwelijk=True,
            plaatsgevonden_op="2019-08-24T14:15:22Z",
        )
        detail_url = reverse(
            "klantinteracties:klantcontact-detail",
            kwargs={"uuid": str(klantcontact.uuid)},
        )
        response = self.client.get(detail_url)
        data = response.json()

        detail_url = reverse(
            "klantinteracties:klantcontact-detail",
            kwargs={"uuid": str(klantcontact.uuid)},
        )
        response = self.client.get(detail_url)
        data = response.json()

        self.assertEqual(data["nummer"], "001234567890")
        self.assertEqual(data["kanaal"], "kanaal")
        self.assertEqual(data["onderwerp"], "onderwerp")
        self.assertEqual(data["inhoud"], "inhoud")
        self.assertEqual(data["taal"], "ndl")
        self.assertEqual(data["plaatsgevondenOp"], "2019-08-24T14:15:22Z")
        self.assertTrue(data["indicatieContactGelukt"])
        self.assertTrue(data["vertrouwelijk"])

        data = {
            "nummer": "007948723947",
        }

        response = self.client.patch(detail_url, data)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.json()

        self.assertEqual(data["nummer"], "007948723947")
        self.assertEqual(data["kanaal"], "kanaal")
        self.assertEqual(data["onderwerp"], "onderwerp")
        self.assertEqual(data["inhoud"], "inhoud")
        self.assertEqual(data["taal"], "ndl")
        self.assertEqual(data["plaatsgevondenOp"], "2019-08-24T14:15:22Z")
        self.assertTrue(data["indicatieContactGelukt"])
        self.assertTrue(data["vertrouwelijk"])

    def test_destroy_klantcontact(self):
        klantcontact = KlantcontactFactory.create()
        detail_url = reverse(
            "klantinteracties:klantcontact-detail",
            kwargs={"uuid": str(klantcontact.uuid)},
        )
        response = self.client.delete(detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        list_url = reverse("klantinteracties:klantcontact-list")
        response = self.client.get(list_url)
        data = response.json()
        self.assertEqual(data["count"], 0)


class BetrokkeneTests(APITestCase):
    def test_list_betrokkene(self):
        list_url = reverse("klantinteracties:betrokkene-list")
        BetrokkeneFactory.create_batch(2)

        response = self.client.get(list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.json()
        self.assertEqual(len(data["results"]), 2)

    def test_read_betrokkene(self):
        betrokkene = BetrokkeneFactory.create()
        detail_url = reverse(
            "klantinteracties:betrokkene-detail",
            kwargs={"uuid": str(betrokkene.uuid)},
        )

        response = self.client.get(detail_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data["url"], "http://testserver" + detail_url)

        with self.subTest("test_expand_digitale_adressen"):
            digitaal_adres = DigitaalAdresFactory(
                betrokkene=betrokkene,
                adres="test",
                soort_digitaal_adres="email",
            )
            response = self.client.get(detail_url, data={"expand": "digitaleAdressen"})
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            data = response.json()
            digitaal_adressen = data["_expand"]["digitaleAdressen"]
            self.assertEqual(len(digitaal_adressen), 1)
            self.assertEqual(digitaal_adressen[0]["uuid"], str(digitaal_adres.uuid))
            self.assertEqual(
                digitaal_adressen[0]["verstrektDoorBetrokkene"]["uuid"],
                str(betrokkene.uuid),
            )

    def test_create_betrokkene_with_partij(self):
        klantcontact = KlantcontactFactory.create()
        partij = PartijFactory.create()
        list_url = reverse("klantinteracties:betrokkene-list")
        data = {
            "hadKlantcontact": {"uuid": str(klantcontact.uuid)},
            "wasPartij": {"uuid": str(partij.uuid)},
            "bezoekadres": {
                "nummeraanduidingId": "1234567890000001",
                "straatnaam": "straat",
                "huisnummer": 10,
                "huisnummertoevoeging": "A2",
                "postcode": "1008 DG",
                "stad": "Amsterdam",
                "adresregel1": "adres1",
                "adresregel2": "adres2",
                "adresregel3": "adres3",
                "land": "NL",
            },
            "correspondentieadres": {
                "nummeraanduidingId": "1234567890000002",
                "straatnaam": "straat",
                "huisnummer": 10,
                "huisnummertoevoeging": "A2",
                "postcode": "1008 DG",
                "stad": "Amsterdam",
                "adresregel1": "adres1",
                "adresregel2": "adres2",
                "adresregel3": "adres3",
                "land": "NL",
            },
            "contactnaam": {
                "voorletters": "P",
                "voornaam": "Phil",
                "voorvoegselAchternaam": "",
                "achternaam": "Bozeman",
            },
            "rol": "vertegenwoordiger",
            "organisatienaam": "Whitechapel",
            "initiator": True,
        }

        response = self.client.post(list_url, data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        data = response.json()

        self.assertEqual(data["wasPartij"]["uuid"], str(partij.uuid))
        self.assertEqual(
            data["bezoekadres"],
            {
                "nummeraanduidingId": "1234567890000001",
                "straatnaam": "straat",
                "huisnummer": 10,
                "huisnummertoevoeging": "A2",
                "postcode": "1008 DG",
                "stad": "Amsterdam",
                "adresregel1": "adres1",
                "adresregel2": "adres2",
                "adresregel3": "adres3",
                "land": "NL",
            },
        )
        self.assertEqual(
            data["correspondentieadres"],
            {
                "nummeraanduidingId": "1234567890000002",
                "straatnaam": "straat",
                "huisnummer": 10,
                "huisnummertoevoeging": "A2",
                "postcode": "1008 DG",
                "stad": "Amsterdam",
                "adresregel1": "adres1",
                "adresregel2": "adres2",
                "adresregel3": "adres3",
                "land": "NL",
            },
        )
        self.assertEqual(
            data["contactnaam"],
            {
                "voorletters": "P",
                "voornaam": "Phil",
                "voorvoegselAchternaam": "",
                "achternaam": "Bozeman",
            },
        )
        self.assertEqual(data["volledigeNaam"], "Phil Bozeman")
        self.assertEqual(data["rol"], "vertegenwoordiger")
        self.assertEqual(data["organisatienaam"], "Whitechapel")
        self.assertTrue(data["initiator"])
        self.assertEqual(data["hadKlantcontact"]["uuid"], str(klantcontact.uuid))

    def test_create_only_required(self):
        response = self.client.post(reverse("klantinteracties:betrokkene-list"), {})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        data = response.json()
        self.assertEqual(
            data["invalidParams"],
            [
                {
                    "name": "hadKlantcontact",
                    "code": "required",
                    "reason": "Dit veld is vereist.",
                },
                {
                    "name": "rol",
                    "code": "required",
                    "reason": "Dit veld is vereist.",
                },
                {
                    "name": "initiator",
                    "code": "required",
                    "reason": "Dit veld is vereist.",
                },
            ],
        )

    def test_update_only_required(self):
        betrokkene = BetrokkeneFactory.create(
            klantcontact=KlantcontactFactory.create(),
            partij=PartijFactory.create(),
        )
        detail_url = reverse(
            "klantinteracties:betrokkene-detail",
            kwargs={"uuid": str(betrokkene.uuid)},
        )
        # PUT
        response = self.client.put(detail_url, {})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        data = response.json()
        self.assertEqual(
            data["invalidParams"],
            [
                {
                    "name": "hadKlantcontact",
                    "code": "required",
                    "reason": "Dit veld is vereist.",
                },
                {
                    "name": "rol",
                    "code": "required",
                    "reason": "Dit veld is vereist.",
                },
                {
                    "name": "initiator",
                    "code": "required",
                    "reason": "Dit veld is vereist.",
                },
            ],
        )
        # PATCH
        response = self.client.patch(detail_url, {})
        data = response.json()
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_create_betrokkene_with_adressen_huisnummer_set_to_none(self):
        klantcontact = KlantcontactFactory.create()
        list_url = reverse("klantinteracties:betrokkene-list")
        data = {
            "hadKlantcontact": {"uuid": str(klantcontact.uuid)},
            "wasPartij": None,
            "bezoekadres": {
                "nummeraanduidingId": "1234567890000001",
                "straatnaam": "straat",
                "huisnummer": None,
                "huisnummertoevoeging": "A2",
                "postcode": "1008 DG",
                "stad": "Amsterdam",
                "adresregel1": "adres1",
                "adresregel2": "adres2",
                "adresregel3": "adres3",
                "land": "NL",
            },
            "correspondentieadres": {
                "nummeraanduidingId": "1234567890000002",
                "straatnaam": "straat",
                "huisnummer": None,
                "huisnummertoevoeging": "A2",
                "postcode": "1008 DG",
                "stad": "Amsterdam",
                "adresregel1": "adres1",
                "adresregel2": "adres2",
                "adresregel3": "adres3",
                "land": "NL",
            },
            "contactnaam": {
                "voorletters": "P",
                "voornaam": "Phil",
                "voorvoegselAchternaam": "",
                "achternaam": "Bozeman",
            },
            "rol": "vertegenwoordiger",
            "organisatienaam": "Whitechapel",
            "initiator": True,
        }

        response = self.client.post(list_url, data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.json()
        self.assertIsNone(data["bezoekadres"]["huisnummer"])
        self.assertIsNone(data["correspondentieadres"]["huisnummer"])

    def test_create_betrokkene(self):
        klantcontact = KlantcontactFactory.create()
        list_url = reverse("klantinteracties:betrokkene-list")
        data = {
            "hadKlantcontact": {"uuid": str(klantcontact.uuid)},
            "wasPartij": None,
            "bezoekadres": {
                "nummeraanduidingId": "1234567890000001",
                "straatnaam": "straat",
                "huisnummer": 10,
                "huisnummertoevoeging": "A2",
                "postcode": "1008 DG",
                "stad": "Amsterdam",
                "adresregel1": "adres1",
                "adresregel2": "adres2",
                "adresregel3": "adres3",
                "land": "NL",
            },
            "correspondentieadres": {
                "nummeraanduidingId": "1234567890000002",
                "straatnaam": "straat",
                "huisnummer": 10,
                "huisnummertoevoeging": "A2",
                "postcode": "1008 DG",
                "stad": "Amsterdam",
                "adresregel1": "adres1",
                "adresregel2": "adres2",
                "adresregel3": "adres3",
                "land": "NL",
            },
            "contactnaam": {
                "voorletters": "P",
                "voornaam": "Phil",
                "voorvoegselAchternaam": "",
                "achternaam": "Bozeman",
            },
            "rol": "vertegenwoordiger",
            "organisatienaam": "Whitechapel",
            "initiator": True,
        }

        response = self.client.post(list_url, data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        data = response.json()

        self.assertIsNone(data["wasPartij"])
        self.assertEqual(
            data["bezoekadres"],
            {
                "nummeraanduidingId": "1234567890000001",
                "straatnaam": "straat",
                "huisnummer": 10,
                "huisnummertoevoeging": "A2",
                "postcode": "1008 DG",
                "stad": "Amsterdam",
                "adresregel1": "adres1",
                "adresregel2": "adres2",
                "adresregel3": "adres3",
                "land": "NL",
            },
        )
        self.assertEqual(
            data["correspondentieadres"],
            {
                "nummeraanduidingId": "1234567890000002",
                "straatnaam": "straat",
                "huisnummer": 10,
                "huisnummertoevoeging": "A2",
                "postcode": "1008 DG",
                "stad": "Amsterdam",
                "adresregel1": "adres1",
                "adresregel2": "adres2",
                "adresregel3": "adres3",
                "land": "NL",
            },
        )
        self.assertEqual(
            data["contactnaam"],
            {
                "voorletters": "P",
                "voornaam": "Phil",
                "voorvoegselAchternaam": "",
                "achternaam": "Bozeman",
            },
        )
        self.assertEqual(data["volledigeNaam"], "Phil Bozeman")
        self.assertEqual(data["rol"], "vertegenwoordiger")
        self.assertEqual(data["organisatienaam"], "Whitechapel")
        self.assertTrue(data["initiator"])
        self.assertEqual(data["hadKlantcontact"]["uuid"], str(klantcontact.uuid))

    def test_update_betrokkene(self):
        klantcontact, klantcontact2 = KlantcontactFactory.create_batch(2)
        partij, partij2 = PartijFactory.create_batch(2)
        betrokkene = BetrokkeneFactory.create(
            klantcontact=klantcontact,
            partij=partij,
            bezoekadres_nummeraanduiding_id="1234567890000001",
            bezoekadres_straatnaam="straat",
            bezoekadres_huisnummer=10,
            bezoekadres_huisnummertoevoeging="A2",
            bezoekadres_postcode="1008 DG",
            bezoekadres_stad="Amsterdam",
            bezoekadres_adresregel1="adres1",
            bezoekadres_adresregel2="adres2",
            bezoekadres_adresregel3="adres3",
            bezoekadres_land="NL",
            correspondentieadres_nummeraanduiding_id="1234567890000002",
            correspondentieadres_straatnaam="straat",
            correspondentieadres_huisnummer=10,
            correspondentieadres_huisnummertoevoeging="A2",
            correspondentieadres_postcode="1008 DG",
            correspondentieadres_stad="Amsterdam",
            correspondentieadres_adresregel1="adres1",
            correspondentieadres_adresregel2="adres2",
            correspondentieadres_adresregel3="adres3",
            correspondentieadres_land="NL",
            contactnaam_voorletters="P",
            contactnaam_voornaam="Phil",
            contactnaam_voorvoegsel_achternaam="",
            contactnaam_achternaam="Bozeman",
            rol="vertegenwoordiger",
            organisatienaam="Whitechapel",
            initiator=True,
        )

        detail_url = reverse(
            "klantinteracties:betrokkene-detail", kwargs={"uuid": str(betrokkene.uuid)}
        )
        response = self.client.get(detail_url)
        data = response.json()

        self.assertEqual(data["wasPartij"]["uuid"], str(partij.uuid))
        self.assertEqual(
            data["bezoekadres"],
            {
                "nummeraanduidingId": "1234567890000001",
                "straatnaam": "straat",
                "huisnummer": 10,
                "huisnummertoevoeging": "A2",
                "postcode": "1008 DG",
                "stad": "Amsterdam",
                "adresregel1": "adres1",
                "adresregel2": "adres2",
                "adresregel3": "adres3",
                "land": "NL",
            },
        )
        self.assertEqual(
            data["correspondentieadres"],
            {
                "nummeraanduidingId": "1234567890000002",
                "straatnaam": "straat",
                "huisnummer": 10,
                "huisnummertoevoeging": "A2",
                "postcode": "1008 DG",
                "stad": "Amsterdam",
                "adresregel1": "adres1",
                "adresregel2": "adres2",
                "adresregel3": "adres3",
                "land": "NL",
            },
        )
        self.assertEqual(
            data["contactnaam"],
            {
                "voorletters": "P",
                "voornaam": "Phil",
                "voorvoegselAchternaam": "",
                "achternaam": "Bozeman",
            },
        )
        self.assertEqual(data["volledigeNaam"], "Phil Bozeman")
        self.assertEqual(data["rol"], "vertegenwoordiger")
        self.assertEqual(data["organisatienaam"], "Whitechapel")
        self.assertTrue(data["initiator"])
        self.assertEqual(data["hadKlantcontact"]["uuid"], str(klantcontact.uuid))

        data = {
            "wasPartij": {"uuid": str(partij2.uuid)},
            "hadKlantcontact": {"uuid": str(klantcontact2.uuid)},
            "bezoekadres": {
                "nummeraanduidingId": "1234567890000001",
                "straatnaam": "changed",
                "huisnummer": 10,
                "huisnummertoevoeging": "changed",
                "postcode": "1001 AB",
                "stad": "Amsterdam",
                "adresregel1": "changed",
                "adresregel2": "changed",
                "adresregel3": "changed",
                "land": "NL",
            },
            "correspondentieadres": {
                "nummeraanduidingId": "1234567890000002",
                "straatnaam": "changed",
                "huisnummer": 10,
                "huisnummertoevoeging": "changed",
                "postcode": "1001 AB",
                "stad": "Amsterdam",
                "adresregel1": "changed",
                "adresregel2": "changed",
                "adresregel3": "changed",
                "land": "NL",
            },
            "contactnaam": {
                "voorletters": "changed",
                "voornaam": "changed",
                "voorvoegselAchternaam": "changed",
                "achternaam": "changed",
            },
            "rol": "klant",
            "organisatienaam": "changed",
            "initiator": False,
        }

        response = self.client.put(detail_url, data)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.json()

        self.assertEqual(data["wasPartij"]["uuid"], str(partij2.uuid))
        self.assertEqual(
            data["bezoekadres"],
            {
                "nummeraanduidingId": "1234567890000001",
                "straatnaam": "changed",
                "huisnummer": 10,
                "huisnummertoevoeging": "changed",
                "postcode": "1001 AB",
                "stad": "Amsterdam",
                "adresregel1": "changed",
                "adresregel2": "changed",
                "adresregel3": "changed",
                "land": "NL",
            },
        )
        self.assertEqual(
            data["correspondentieadres"],
            {
                "nummeraanduidingId": "1234567890000002",
                "straatnaam": "changed",
                "huisnummer": 10,
                "huisnummertoevoeging": "changed",
                "postcode": "1001 AB",
                "stad": "Amsterdam",
                "adresregel1": "changed",
                "adresregel2": "changed",
                "adresregel3": "changed",
                "land": "NL",
            },
        )
        self.assertEqual(
            data["contactnaam"],
            {
                "voorletters": "changed",
                "voornaam": "changed",
                "voorvoegselAchternaam": "changed",
                "achternaam": "changed",
            },
        )
        self.assertEqual(data["volledigeNaam"], "changed changed changed")
        self.assertEqual(data["rol"], "klant")
        self.assertEqual(data["organisatienaam"], "changed")
        self.assertFalse(data["initiator"])
        self.assertEqual(data["hadKlantcontact"]["uuid"], str(klantcontact2.uuid))

    def test_partial_update_betrokkene(self):
        klantcontact = KlantcontactFactory.create()
        partij = PartijFactory.create()
        betrokkene = BetrokkeneFactory.create(
            klantcontact=klantcontact,
            partij=partij,
            bezoekadres_nummeraanduiding_id="1234567890000001",
            bezoekadres_straatnaam="straat",
            bezoekadres_huisnummer=10,
            bezoekadres_huisnummertoevoeging="A2",
            bezoekadres_postcode="1008 DG",
            bezoekadres_stad="Amsterdam",
            bezoekadres_adresregel1="adres1",
            bezoekadres_adresregel2="adres2",
            bezoekadres_adresregel3="adres3",
            bezoekadres_land="NL",
            correspondentieadres_nummeraanduiding_id="1234567890000002",
            correspondentieadres_straatnaam="straat",
            correspondentieadres_huisnummer=10,
            correspondentieadres_huisnummertoevoeging="A2",
            correspondentieadres_postcode="1008 DG",
            correspondentieadres_stad="Amsterdam",
            correspondentieadres_adresregel1="adres1",
            correspondentieadres_adresregel2="adres2",
            correspondentieadres_adresregel3="adres3",
            correspondentieadres_land="NL",
            contactnaam_voorletters="P",
            contactnaam_voornaam="Phil",
            contactnaam_voorvoegsel_achternaam="",
            contactnaam_achternaam="Bozeman",
            rol="vertegenwoordiger",
            organisatienaam="Whitechapel",
            initiator=True,
        )

        detail_url = reverse(
            "klantinteracties:betrokkene-detail", kwargs={"uuid": str(betrokkene.uuid)}
        )
        response = self.client.get(detail_url)
        data = response.json()

        self.assertEqual(data["wasPartij"]["uuid"], str(partij.uuid))
        self.assertEqual(
            data["bezoekadres"],
            {
                "nummeraanduidingId": "1234567890000001",
                "straatnaam": "straat",
                "huisnummer": 10,
                "huisnummertoevoeging": "A2",
                "postcode": "1008 DG",
                "stad": "Amsterdam",
                "adresregel1": "adres1",
                "adresregel2": "adres2",
                "adresregel3": "adres3",
                "land": "NL",
            },
        )
        self.assertEqual(
            data["correspondentieadres"],
            {
                "nummeraanduidingId": "1234567890000002",
                "straatnaam": "straat",
                "huisnummer": 10,
                "huisnummertoevoeging": "A2",
                "postcode": "1008 DG",
                "stad": "Amsterdam",
                "adresregel1": "adres1",
                "adresregel2": "adres2",
                "adresregel3": "adres3",
                "land": "NL",
            },
        )
        self.assertEqual(
            data["contactnaam"],
            {
                "voorletters": "P",
                "voornaam": "Phil",
                "voorvoegselAchternaam": "",
                "achternaam": "Bozeman",
            },
        )
        self.assertEqual(data["volledigeNaam"], "Phil Bozeman")
        self.assertEqual(data["rol"], "vertegenwoordiger")
        self.assertEqual(data["organisatienaam"], "Whitechapel")
        self.assertTrue(data["initiator"])
        self.assertEqual(data["hadKlantcontact"]["uuid"], str(klantcontact.uuid))

        data = {
            "bezoekadres": {
                "nummeraanduidingId": "1234567890000001",
                "straatnaam": "changed",
                "huisnummer": 10,
                "huisnummertoevoeging": "changed",
                "postcode": "1001 AB",
                "stad": "Amsterdam",
                "adresregel1": "changed",
                "adresregel2": "changed",
                "adresregel3": "changed",
                "land": "NL",
            },
        }

        response = self.client.patch(detail_url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()

        self.assertEqual(data["wasPartij"]["uuid"], str(partij.uuid))
        self.assertEqual(
            data["bezoekadres"],
            {
                "nummeraanduidingId": "1234567890000001",
                "straatnaam": "changed",
                "huisnummer": 10,
                "huisnummertoevoeging": "changed",
                "postcode": "1001 AB",
                "stad": "Amsterdam",
                "adresregel1": "changed",
                "adresregel2": "changed",
                "adresregel3": "changed",
                "land": "NL",
            },
        )
        self.assertEqual(
            data["correspondentieadres"],
            {
                "nummeraanduidingId": "1234567890000002",
                "straatnaam": "straat",
                "huisnummer": 10,
                "huisnummertoevoeging": "A2",
                "postcode": "1008 DG",
                "stad": "Amsterdam",
                "adresregel1": "adres1",
                "adresregel2": "adres2",
                "adresregel3": "adres3",
                "land": "NL",
            },
        )
        self.assertEqual(
            data["contactnaam"],
            {
                "voorletters": "P",
                "voornaam": "Phil",
                "voorvoegselAchternaam": "",
                "achternaam": "Bozeman",
            },
        )
        self.assertEqual(data["volledigeNaam"], "Phil Bozeman")
        self.assertEqual(data["rol"], "vertegenwoordiger")
        self.assertEqual(data["organisatienaam"], "Whitechapel")
        self.assertTrue(data["initiator"])
        self.assertEqual(data["hadKlantcontact"]["uuid"], str(klantcontact.uuid))

    def test_destroy_betrokkene(self):
        betrokkene = BetrokkeneFactory.create()
        detail_url = reverse(
            "klantinteracties:betrokkene-detail", kwargs={"uuid": str(betrokkene.uuid)}
        )
        response = self.client.delete(detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        list_url = reverse("klantinteracties:betrokkene-list")
        response = self.client.get(list_url)
        data = response.json()
        self.assertEqual(data["count"], 0)


class BijlageTests(APITestCase):
    def test_list_bijlage(self):
        list_url = reverse("klantinteracties:bijlage-list")
        BijlageFactory.create_batch(2)

        response = self.client.get(list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.json()
        self.assertEqual(len(data["results"]), 2)

    def test_read_bijlage(self):
        bijlage = BijlageFactory.create()
        detail_url = reverse(
            "klantinteracties:bijlage-detail", kwargs={"uuid": str(bijlage.uuid)}
        )

        response = self.client.get(detail_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data["url"], "http://testserver" + detail_url)

    def test_create_bijlage(self):
        list_url = reverse("klantinteracties:bijlage-list")
        data = {
            "wasBijlageVanKlantcontact": None,
            "bijlageidentificator": {
                "codeObjecttype": "codeObjecttype",
                "codeSoortObjectId": "codeSoortObjectId",
                "objectId": "objectId",
                "codeRegister": "codeRegister",
            },
        }

        response = self.client.post(list_url, data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        data = response.json()

        self.assertEqual(data["wasBijlageVanKlantcontact"], None)
        self.assertEqual(
            data["bijlageidentificator"],
            {
                "codeObjecttype": "codeObjecttype",
                "codeSoortObjectId": "codeSoortObjectId",
                "objectId": "objectId",
                "codeRegister": "codeRegister",
            },
        )

        with self.subTest("create_bijlage_with_klantcontact"):
            klantcontact = KlantcontactFactory.create()
            data = {
                "wasBijlageVanKlantcontact": {"uuid": str(klantcontact.uuid)},
                "bijlageidentificator": {
                    "codeObjecttype": "codeObjecttype",
                    "codeSoortObjectId": "codeSoortObjectId",
                    "objectId": "objectId",
                    "codeRegister": "codeRegister",
                },
            }
            response = self.client.post(list_url, data)

            self.assertEqual(response.status_code, status.HTTP_201_CREATED)

            data = response.json()

            self.assertEqual(
                data["wasBijlageVanKlantcontact"]["uuid"], str(klantcontact.uuid)
            )
            self.assertEqual(
                data["bijlageidentificator"],
                {
                    "codeObjecttype": "codeObjecttype",
                    "codeSoortObjectId": "codeSoortObjectId",
                    "objectId": "objectId",
                    "codeRegister": "codeRegister",
                },
            )

    def test_update_bijlage(self):
        klantcontact, klantcontact2 = KlantcontactFactory.create_batch(2)
        bijlage = BijlageFactory.create(
            klantcontact=klantcontact,
            bijlageidentificator_code_objecttype="codeObjecttype",
            bijlageidentificator_code_soort_object_id="codeSoortObjectId",
            bijlageidentificator_object_id="objectId",
            bijlageidentificator_code_register="codeRegister",
        )
        detail_url = reverse(
            "klantinteracties:bijlage-detail", kwargs={"uuid": str(bijlage.uuid)}
        )
        response = self.client.get(detail_url)
        data = response.json()

        self.assertEqual(
            data["wasBijlageVanKlantcontact"]["uuid"], str(klantcontact.uuid)
        )
        self.assertEqual(
            data["bijlageidentificator"],
            {
                "codeObjecttype": "codeObjecttype",
                "codeSoortObjectId": "codeSoortObjectId",
                "objectId": "objectId",
                "codeRegister": "codeRegister",
            },
        )

        data = {
            "wasBijlageVanKlantcontact": {"uuid": str(klantcontact2.uuid)},
            "bijlageidentificator": {
                "codeObjecttype": "changed",
                "codeSoortObjectId": "changed",
                "objectId": "changed",
                "codeRegister": "changed",
            },
        }

        response = self.client.put(detail_url, data)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.json()

        self.assertEqual(
            data["wasBijlageVanKlantcontact"]["uuid"], str(klantcontact2.uuid)
        )
        self.assertEqual(
            data["bijlageidentificator"],
            {
                "codeObjecttype": "changed",
                "codeSoortObjectId": "changed",
                "objectId": "changed",
                "codeRegister": "changed",
            },
        )

        with self.subTest("unset_klantcontact"):
            data = {
                "wasBijlageVanKlantcontact": None,
                "bijlageidentificator": {
                    "codeObjecttype": "changed",
                    "codeSoortObjectId": "changed",
                    "objectId": "changed",
                    "codeRegister": "changed",
                },
            }

            response = self.client.put(detail_url, data)

            self.assertEqual(response.status_code, status.HTTP_200_OK)

            data = response.json()

            self.assertIsNone(data["wasBijlageVanKlantcontact"])
            self.assertEqual(
                data["bijlageidentificator"],
                {
                    "codeObjecttype": "changed",
                    "codeSoortObjectId": "changed",
                    "objectId": "changed",
                    "codeRegister": "changed",
                },
            )

    def test_partial_update_bijlage(self):
        klantcontact = KlantcontactFactory.create()
        bijlage = BijlageFactory.create(
            klantcontact=klantcontact,
            bijlageidentificator_code_objecttype="codeObjecttype",
            bijlageidentificator_code_soort_object_id="codeSoortObjectId",
            bijlageidentificator_object_id="objectId",
            bijlageidentificator_code_register="codeRegister",
        )
        detail_url = reverse(
            "klantinteracties:bijlage-detail", kwargs={"uuid": str(bijlage.uuid)}
        )
        response = self.client.get(detail_url)
        data = response.json()

        self.assertEqual(
            data["wasBijlageVanKlantcontact"]["uuid"], str(klantcontact.uuid)
        )
        self.assertEqual(
            data["bijlageidentificator"],
            {
                "codeObjecttype": "codeObjecttype",
                "codeSoortObjectId": "codeSoortObjectId",
                "objectId": "objectId",
                "codeRegister": "codeRegister",
            },
        )

        data = {
            "bijlageidentificator": {
                "codeObjecttype": "changed",
                "codeSoortObjectId": "changed",
                "objectId": "changed",
                "codeRegister": "changed",
            },
        }

        response = self.client.patch(detail_url, data)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.json()

        self.assertEqual(
            data["wasBijlageVanKlantcontact"]["uuid"], str(klantcontact.uuid)
        )
        self.assertEqual(
            data["bijlageidentificator"],
            {
                "codeObjecttype": "changed",
                "codeSoortObjectId": "changed",
                "objectId": "changed",
                "codeRegister": "changed",
            },
        )

    def test_destroy_bijlage(self):
        bijlage = BijlageFactory.create()
        detail_url = reverse(
            "klantinteracties:bijlage-detail", kwargs={"uuid": str(bijlage.uuid)}
        )
        response = self.client.delete(detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        list_url = reverse("klantinteracties:bijlage-list")
        response = self.client.get(list_url)
        data = response.json()
        self.assertEqual(data["count"], 0)

    def test_filter_bijlage_by_all_identificator_fields(self):
        list_url = reverse("klantinteracties:bijlage-list")

        obj = BijlageFactory.create(
            bijlageidentificator_code_objecttype="typeA",
            bijlageidentificator_code_soort_object_id="soortA",
            bijlageidentificator_object_id="idA",
            bijlageidentificator_code_register="regA",
        )
        BijlageFactory.create(
            bijlageidentificator_code_objecttype="typeB",
            bijlageidentificator_code_soort_object_id="soortB",
            bijlageidentificator_object_id="idB",
            bijlageidentificator_code_register="regB",
        )

        response = self.client.get(list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(len(data["results"]), 2)

        filters = {
            "bijlageidentificatorCodeObjecttype": "typeA",
            "bijlageidentificatorCodeSoortObjectId": "soortA",
            "bijlageidentificatorObjectId": "idA",
            "bijlageidentificatorCodeRegister": "regA",
        }

        for key, value in filters.items():
            with self.subTest(f"Filter by {key}={value}"):
                response = self.client.get(list_url, {key: value})
                self.assertEqual(
                    response.status_code, status.HTTP_200_OK, response.data
                )
                data = response.json()
                self.assertEqual(len(data["results"]), 1)
                self.assertEqual(data["results"][0]["uuid"], str(obj.uuid))

        with self.subTest("Filter with no match"):
            response = self.client.get(
                list_url, {"bijlageidentificatorCodeObjecttype": "typeC"}
            )
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertEqual(len(response.json()["results"]), 0)

    def test_filter_bijlage_by_klantcontact_uuid(self):
        list_url = reverse("klantinteracties:bijlage-list")

        obj = BijlageFactory.create()
        BijlageFactory.create()

        response = self.client.get(
            list_url, {"klantcontact__uuid": str(obj.klantcontact.uuid)}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(len(data["results"]), 1)
        self.assertEqual(data["results"][0]["uuid"], str(obj.uuid))


class OnderwerpobjectTests(APITestCase):
    def test_list_onderwerpobject(self):
        list_url = reverse("klantinteracties:onderwerpobject-list")
        OnderwerpobjectFactory.create_batch(2)

        response = self.client.get(list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.json()
        self.assertEqual(len(data["results"]), 2)

    def test_read_onderwerpobject(self):
        onderwerpobject = OnderwerpobjectFactory.create()
        detail_url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": str(onderwerpobject.uuid)},
        )

        response = self.client.get(detail_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data["url"], "http://testserver" + detail_url)

    def test_create_onderwerpobject(self):
        list_url = reverse("klantinteracties:onderwerpobject-list")
        data = {
            "klantcontact": None,
            "wasKlantcontact": None,
            "onderwerpobjectidentificator": {
                "codeObjecttype": "codeObjecttype",
                "codeSoortObjectId": "codeSoortObjectId",
                "objectId": "objectId",
                "codeRegister": "codeRegister",
            },
        }

        response = self.client.post(list_url, data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        data = response.json()

        self.assertEqual(data["klantcontact"], None)
        self.assertEqual(data["wasKlantcontact"], None)
        self.assertEqual(
            data["onderwerpobjectidentificator"],
            {
                "codeObjecttype": "codeObjecttype",
                "codeSoortObjectId": "codeSoortObjectId",
                "objectId": "objectId",
                "codeRegister": "codeRegister",
            },
        )

        with self.subTest("create_onderwerpobject_with_klantcontact"):
            klantcontact2 = KlantcontactFactory.create()
            data = {
                "klantcontact": {"uuid": str(klantcontact2.uuid)},
                "wasKlantcontact": None,
                "onderwerpobjectidentificator": {
                    "codeObjecttype": "codeObjecttype",
                    "codeSoortObjectId": "codeSoortObjectId",
                    "objectId": "objectId",
                    "codeRegister": "codeRegister",
                },
            }
            response = self.client.post(list_url, data)

            self.assertEqual(response.status_code, status.HTTP_201_CREATED)

            data = response.json()

            self.assertEqual(data["klantcontact"]["uuid"], str(klantcontact2.uuid))
            self.assertIsNone(data["wasKlantcontact"])
            self.assertEqual(
                data["onderwerpobjectidentificator"],
                {
                    "codeObjecttype": "codeObjecttype",
                    "codeSoortObjectId": "codeSoortObjectId",
                    "objectId": "objectId",
                    "codeRegister": "codeRegister",
                },
            )

        with self.subTest("create_onderwerpobject_with_was_klantcontact"):
            klantcontact3 = KlantcontactFactory.create()
            data = {
                "klantcontact": None,
                "wasKlantcontact": {"uuid": str(klantcontact3.uuid)},
                "onderwerpobjectidentificator": {
                    "codeObjecttype": "codeObjecttype",
                    "codeSoortObjectId": "codeSoortObjectId",
                    "objectId": "objectId",
                    "codeRegister": "codeRegister",
                },
            }
            response = self.client.post(list_url, data)

            self.assertEqual(response.status_code, status.HTTP_201_CREATED)

            data = response.json()

            self.assertIsNone(data["klantcontact"])
            self.assertEqual(data["wasKlantcontact"]["uuid"], str(klantcontact3.uuid))
            self.assertEqual(
                data["onderwerpobjectidentificator"],
                {
                    "codeObjecttype": "codeObjecttype",
                    "codeSoortObjectId": "codeSoortObjectId",
                    "objectId": "objectId",
                    "codeRegister": "codeRegister",
                },
            )

    def test_update_onderwerpobject(self):
        (
            klantcontact,
            klantcontact2,
            klantcontact3,
            klantcontact4,
        ) = KlantcontactFactory.create_batch(4)
        onderwerpobject = OnderwerpobjectFactory.create(
            klantcontact=klantcontact,
            was_klantcontact=klantcontact3,
            onderwerpobjectidentificator_code_objecttype="codeObjecttype",
            onderwerpobjectidentificator_code_soort_object_id="codeSoortObjectId",
            onderwerpobjectidentificator_object_id="objectId",
            onderwerpobjectidentificator_code_register="codeRegister",
        )
        detail_url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": str(onderwerpobject.uuid)},
        )
        response = self.client.get(detail_url)
        data = response.json()

        self.assertEqual(data["klantcontact"]["uuid"], str(klantcontact.uuid))
        self.assertEqual(data["wasKlantcontact"]["uuid"], str(klantcontact3.uuid))
        self.assertEqual(
            data["onderwerpobjectidentificator"],
            {
                "codeObjecttype": "codeObjecttype",
                "codeSoortObjectId": "codeSoortObjectId",
                "objectId": "objectId",
                "codeRegister": "codeRegister",
            },
        )

        data = {
            "klantcontact": {"uuid": str(klantcontact2.uuid)},
            "wasKlantcontact": {"uuid": str(klantcontact4.uuid)},
            "onderwerpobjectidentificator": {
                "codeObjecttype": "changed",
                "codeSoortObjectId": "changed",
                "objectId": "changed",
                "codeRegister": "changed",
            },
        }

        response = self.client.put(detail_url, data)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.json()

        self.assertEqual(data["klantcontact"]["uuid"], str(klantcontact2.uuid))
        self.assertEqual(data["wasKlantcontact"]["uuid"], str(klantcontact4.uuid))
        self.assertEqual(
            data["onderwerpobjectidentificator"],
            {
                "codeObjecttype": "changed",
                "codeSoortObjectId": "changed",
                "objectId": "changed",
                "codeRegister": "changed",
            },
        )

        with self.subTest("unset_klantcontact"):
            data = {
                "klantcontact": None,
                "wasKlantcontact": None,
                "onderwerpobjectidentificator": {
                    "codeObjecttype": "changed",
                    "codeSoortObjectId": "changed",
                    "objectId": "changed",
                    "codeRegister": "changed",
                },
            }

            response = self.client.put(detail_url, data)

            self.assertEqual(response.status_code, status.HTTP_200_OK)

            data = response.json()

            self.assertIsNone(data["klantcontact"])
            self.assertIsNone(data["wasKlantcontact"])
            self.assertEqual(
                data["onderwerpobjectidentificator"],
                {
                    "codeObjecttype": "changed",
                    "codeSoortObjectId": "changed",
                    "objectId": "changed",
                    "codeRegister": "changed",
                },
            )

    def test_partial_update_onderwerpobject(self):
        klantcontact, klantcontact2 = KlantcontactFactory.create_batch(2)
        onderwerpobject = OnderwerpobjectFactory.create(
            klantcontact=klantcontact,
            was_klantcontact=klantcontact2,
            onderwerpobjectidentificator_code_objecttype="codeObjecttype",
            onderwerpobjectidentificator_code_soort_object_id="codeSoortObjectId",
            onderwerpobjectidentificator_object_id="objectId",
            onderwerpobjectidentificator_code_register="codeRegister",
        )
        detail_url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": str(onderwerpobject.uuid)},
        )
        response = self.client.get(detail_url)
        data = response.json()

        self.assertEqual(data["klantcontact"]["uuid"], str(klantcontact.uuid))
        self.assertEqual(data["wasKlantcontact"]["uuid"], str(klantcontact2.uuid))
        self.assertEqual(
            data["onderwerpobjectidentificator"],
            {
                "codeObjecttype": "codeObjecttype",
                "codeSoortObjectId": "codeSoortObjectId",
                "objectId": "objectId",
                "codeRegister": "codeRegister",
            },
        )

        data = {
            "onderwerpobjectidentificator": {
                "codeObjecttype": "changed",
                "codeSoortObjectId": "changed",
                "objectId": "changed",
                "codeRegister": "changed",
            },
        }

        response = self.client.patch(detail_url, data)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.json()

        self.assertEqual(data["klantcontact"]["uuid"], str(klantcontact.uuid))
        self.assertEqual(data["wasKlantcontact"]["uuid"], str(klantcontact2.uuid))
        self.assertEqual(
            data["onderwerpobjectidentificator"],
            {
                "codeObjecttype": "changed",
                "codeSoortObjectId": "changed",
                "objectId": "changed",
                "codeRegister": "changed",
            },
        )

    def test_filter_onderwerpobject_by_all_identificator_fields(self):
        list_url = reverse("klantinteracties:onderwerpobject-list")

        obj = OnderwerpobjectFactory.create(
            onderwerpobjectidentificator_code_objecttype="typeA",
            onderwerpobjectidentificator_code_soort_object_id="soortA",
            onderwerpobjectidentificator_object_id="idA",
            onderwerpobjectidentificator_code_register="regA",
        )
        OnderwerpobjectFactory.create(
            onderwerpobjectidentificator_code_objecttype="typeB",
            onderwerpobjectidentificator_code_soort_object_id="soortB",
            onderwerpobjectidentificator_object_id="idB",
            onderwerpobjectidentificator_code_register="regB",
        )

        response = self.client.get(list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(len(data["results"]), 2)

        filters = {
            "onderwerpobjectidentificatorCodeObjecttype": "typeA",
            "onderwerpobjectidentificatorCodeSoortObjectId": "soortA",
            "onderwerpobjectidentificatorObjectId": "idA",
            "onderwerpobjectidentificatorCodeRegister": "regA",
        }

        for key, value in filters.items():
            with self.subTest(f"Filter by {key}={value}"):
                response = self.client.get(list_url, {key: value})
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                data = response.json()
                self.assertEqual(len(data["results"]), 1)
                self.assertEqual(data["results"][0]["uuid"], str(obj.uuid))

        with self.subTest("Filter with no match"):
            response = self.client.get(
                list_url, {"onderwerpobjectidentificatorCodeObjecttype": "typeC"}
            )
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertEqual(len(response.json()["results"]), 0)

    def test_filter_onderwerpobject_by_klantcontact_filters(self):
        list_url = reverse("klantinteracties:onderwerpobject-list")

        klantcontact_uuid_a = uuid.uuid4()
        klantcontact_uuid_b = uuid.uuid4()

        was_klantcontact_uuid_a = uuid.uuid4()
        was_klantcontact_uuid_b = uuid.uuid4()

        obj = OnderwerpobjectFactory.create(
            klantcontact__uuid=klantcontact_uuid_a,
            was_klantcontact__uuid=was_klantcontact_uuid_a,
        )
        OnderwerpobjectFactory.create(
            klantcontact__uuid=klantcontact_uuid_b,
            was_klantcontact__uuid=was_klantcontact_uuid_b,
        )

        response = self.client.get(list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(len(data["results"]), 2)

        was_klantcontact_url_a = reverse(
            "klantinteracties:klantcontact-detail",
            kwargs={"uuid": was_klantcontact_uuid_a},
        )

        klantcontact_url_a = reverse(
            "klantinteracties:klantcontact-detail", kwargs={"uuid": klantcontact_uuid_a}
        )

        filters = {
            "wasKlantcontact__uuid": was_klantcontact_uuid_a,
            "wasKlantcontact__url": "https://testserver.com" + was_klantcontact_url_a,
            "klantcontact__uuid": klantcontact_uuid_a,
            "klantcontact__url": "https://testserver.com" + klantcontact_url_a,
        }

        for key, value in filters.items():
            with self.subTest(f"Filter by {key}={value}"):
                response = self.client.get(list_url, {key: value})
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                data = response.json()
                self.assertEqual(len(data["results"]), 1)
                self.assertEqual(data["results"][0]["uuid"], str(obj.uuid))

    def test_destroy_with_cascade_true(self):
        klantcontact = KlantcontactFactory.create()
        was_klantcontact = KlantcontactFactory.create()

        onderwerpobject = OnderwerpobjectFactory.create(
            klantcontact=klantcontact,
            was_klantcontact=was_klantcontact,
        )

        url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": onderwerpobject.uuid},
        )

        response = self.client.delete(f"{url}?cascade=true")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertFalse(
            Onderwerpobject.objects.filter(uuid=onderwerpobject.uuid).exists()
        )

        self.assertFalse(Klantcontact.objects.filter(uuid=klantcontact.uuid).exists())
        self.assertFalse(
            Klantcontact.objects.filter(uuid=was_klantcontact.uuid).exists()
        )

        self.assertEqual(response.json(), {"behouden": []})

    def test_destroy_with_cascade_false(self):
        klantcontact = KlantcontactFactory.create()
        onderwerpobject = OnderwerpobjectFactory.create(klantcontact=klantcontact)

        url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": onderwerpobject.uuid},
        )

        response = self.client.delete(f"{url}?cascade=false")

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        self.assertFalse(
            Onderwerpobject.objects.filter(uuid=onderwerpobject.uuid).exists()
        )

        self.assertTrue(Klantcontact.objects.filter(uuid=klantcontact.uuid).exists())

    def test_destroy_with_cascade_shared_klantcontact(self):
        shared_klantcontact = KlantcontactFactory.create()
        shared_was_klantcontact = KlantcontactFactory.create()

        onderwerpobject1 = OnderwerpobjectFactory.create(
            klantcontact=shared_klantcontact,
            was_klantcontact=shared_was_klantcontact,
        )
        onderwerpobject2 = OnderwerpobjectFactory.create(
            klantcontact=shared_klantcontact,
            was_klantcontact=shared_was_klantcontact,
        )

        url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": onderwerpobject1.uuid},
        )

        response = self.client.delete(f"{url}?cascade=true")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertFalse(
            Onderwerpobject.objects.filter(uuid=onderwerpobject1.uuid).exists()
        )
        self.assertTrue(
            Klantcontact.objects.filter(uuid=shared_klantcontact.uuid).exists()
        )
        self.assertTrue(
            Klantcontact.objects.filter(uuid=shared_was_klantcontact.uuid).exists()
        )

        self.assertTrue(
            Onderwerpobject.objects.filter(uuid=onderwerpobject2.uuid).exists()
        )

        remaining_urls = response.json()["behouden"]

        expected_urls = [
            f"http://testserver{reverse('klantinteracties:klantcontact-detail', kwargs={'uuid': shared_klantcontact.uuid, 'version': '1'})}",
            f"http://testserver{reverse('klantinteracties:klantcontact-detail', kwargs={'uuid': shared_was_klantcontact.uuid, 'version': '1'})}",
        ]

        for url in expected_urls:
            self.assertIn(url, remaining_urls)

    def test_destroy_with_cascade_removes_betrokkene(self):
        klantcontact = KlantcontactFactory.create()
        betrokkene = BetrokkeneFactory.create(klantcontact=klantcontact)
        onderwerpobject = OnderwerpobjectFactory.create(klantcontact=klantcontact)

        url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": onderwerpobject.uuid},
        )
        response = self.client.delete(f"{url}?cascade=true")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertFalse(
            Onderwerpobject.objects.filter(uuid=onderwerpobject.uuid).exists()
        )
        self.assertFalse(Klantcontact.objects.filter(uuid=klantcontact.uuid).exists())

        self.assertFalse(Betrokkene.objects.filter(uuid=betrokkene.uuid).exists())
        self.assertEqual(response.json(), {"behouden": []})

    def test_digitaaladres_deleted_when_betrokkene_removed(self):
        klantcontact = KlantcontactFactory.create()
        betrokkene = BetrokkeneFactory.create(klantcontact=klantcontact)

        digitaaladres = DigitaalAdresFactory.create(betrokkene=betrokkene, partij=None)

        onderwerpobject = OnderwerpobjectFactory.create(klantcontact=klantcontact)

        url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": onderwerpobject.uuid},
        )
        response = self.client.delete(f"{url}?cascade=true")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertFalse(Betrokkene.objects.filter(uuid=betrokkene.uuid).exists())

        self.assertFalse(DigitaalAdres.objects.filter(uuid=digitaaladres.uuid).exists())

    def test_digitaaladres_not_deleted_if_linked_to_partij(self):
        klantcontact = KlantcontactFactory.create()
        betrokkene = BetrokkeneFactory.create(klantcontact=klantcontact)

        partij = PartijFactory.create()
        digitaaladres = DigitaalAdresFactory.create(
            betrokkene=betrokkene, partij=partij
        )

        onderwerpobject = OnderwerpobjectFactory.create(klantcontact=klantcontact)

        url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": onderwerpobject.uuid},
        )

        response = self.client.delete(f"{url}?cascade=true")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertFalse(Betrokkene.objects.filter(uuid=betrokkene.uuid).exists())
        self.assertTrue(DigitaalAdres.objects.filter(uuid=digitaaladres.uuid).exists())

    def test_destroy_cascade_deletes_bijlage(self):
        klantcontact = KlantcontactFactory.create()
        onderwerpobject = OnderwerpobjectFactory.create(klantcontact=klantcontact)
        bijlage = BijlageFactory.create(klantcontact=klantcontact)

        url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": onderwerpobject.uuid},
        )
        response = self.client.delete(f"{url}?cascade=true")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertFalse(
            Onderwerpobject.objects.filter(uuid=onderwerpobject.uuid).exists()
        )
        self.assertFalse(Klantcontact.objects.filter(uuid=klantcontact.uuid).exists())
        self.assertFalse(Bijlage.objects.filter(uuid=bijlage.uuid).exists())

        self.assertEqual(response.json(), {"behouden": []})

    def test_destroy_cascade_deletes_internetaak(self):
        klantcontact = KlantcontactFactory.create()
        onderwerpobject = OnderwerpobjectFactory.create(klantcontact=klantcontact)
        interne_taak = InterneTaakFactory.create(
            klantcontact=klantcontact, status=Taakstatus.te_verwerken
        )

        url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": onderwerpobject.uuid},
        )
        response = self.client.delete(f"{url}?cascade=true")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertFalse(
            Onderwerpobject.objects.filter(uuid=onderwerpobject.uuid).exists()
        )
        self.assertFalse(Klantcontact.objects.filter(uuid=klantcontact.uuid).exists())
        self.assertFalse(InterneTaak.objects.filter(uuid=interne_taak.uuid).exists())

    def test_destroy_cascade_deletes_actorklantcontact(self):
        klantcontact = KlantcontactFactory.create()
        onderwerpobject = OnderwerpobjectFactory.create(klantcontact=klantcontact)
        actor = ActorFactory.create()
        actor_kc = ActorKlantcontact.objects.create(
            actor=actor, klantcontact=klantcontact
        )

        url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": onderwerpobject.uuid},
        )
        response = self.client.delete(f"{url}?cascade=true")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(
            Onderwerpobject.objects.filter(uuid=onderwerpobject.uuid).exists()
        )
        self.assertFalse(Klantcontact.objects.filter(uuid=klantcontact.uuid).exists())
        self.assertFalse(ActorKlantcontact.objects.filter(uuid=actor_kc.uuid).exists())
        self.assertTrue(Actor.objects.filter(uuid=actor.uuid).exists())

        self.assertEqual(response.json(), {"behouden": []})

    def test_destroy_with_cascade_true_remaining_klantcontacten(self):
        shared_klantcontact = KlantcontactFactory.create()
        shared_was_klantcontact = KlantcontactFactory.create()

        onderwerpobject1 = OnderwerpobjectFactory.create(
            klantcontact=shared_klantcontact,
            was_klantcontact=shared_was_klantcontact,
        )
        onderwerpobject2 = OnderwerpobjectFactory.create(
            klantcontact=shared_klantcontact,
            was_klantcontact=shared_was_klantcontact,
        )

        url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": onderwerpobject1.uuid},
        )

        response = self.client.delete(f"{url}?cascade=true")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertFalse(
            Onderwerpobject.objects.filter(uuid=onderwerpobject1.uuid).exists()
        )

        self.assertTrue(
            Onderwerpobject.objects.filter(uuid=onderwerpobject2.uuid).exists()
        )

        self.assertTrue(
            Klantcontact.objects.filter(uuid=shared_klantcontact.uuid).exists()
        )
        self.assertTrue(
            Klantcontact.objects.filter(uuid=shared_was_klantcontact.uuid).exists()
        )

        remaining_urls = response.json()["behouden"]

        expected_urls = [
            self.client.get(
                reverse(
                    "klantinteracties:klantcontact-detail",
                    kwargs={"uuid": shared_klantcontact.uuid, "version": "1"},
                )
            ).request["PATH_INFO"],
            self.client.get(
                reverse(
                    "klantinteracties:klantcontact-detail",
                    kwargs={"uuid": shared_was_klantcontact.uuid, "version": "1"},
                )
            ).request["PATH_INFO"],
        ]

        expected_urls = [f"http://testserver{url}" for url in expected_urls]

        for url in expected_urls:
            self.assertIn(url, remaining_urls)

    def test_destroy_with_cascade_true_logs_klantcontact_uuids(self):
        klantcontact = KlantcontactFactory.create()
        was_klantcontact = KlantcontactFactory.create()

        onderwerpobject = OnderwerpobjectFactory.create(
            klantcontact=klantcontact,
            was_klantcontact=was_klantcontact,
        )

        url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": onderwerpobject.uuid},
        )

        with capture_logs() as cap_logs:
            response = self.client.delete(f"{url}?cascade=true")
            self.assertEqual(response.status_code, status.HTTP_200_OK)

        deleted_logs = [
            log for log in cap_logs if log.get("event") == "onderwerpobject_deleted"
        ]
        self.assertEqual(len(deleted_logs), 1)

        log = deleted_logs[0]
        self.assertEqual(log["uuid"], str(onderwerpobject.uuid))
        self.assertTrue(log["cascade"])
        self.assertEqual(log["klantcontact_uuid"], str(klantcontact.uuid))
        self.assertEqual(log["was_klantcontact_uuid"], str(was_klantcontact.uuid))
        self.assertEqual(log["remaining_klantcontacten"], [])


class ActorKlantcontactTests(APITestCase):
    def test_list_actorklantcontact(self):
        list_url = reverse("klantinteracties:actorklantcontact-list")
        ActorKlantcontactFactory.create_batch(2)

        response = self.client.get(list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.json()
        self.assertEqual(len(data["results"]), 2)

    def test_read_actorklantcontact(self):
        actorklantcontact = ActorKlantcontactFactory.create()
        detail_url = reverse(
            "klantinteracties:actorklantcontact-detail",
            kwargs={"uuid": str(actorklantcontact.uuid)},
        )

        response = self.client.get(detail_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data["url"], "http://testserver" + detail_url)

    def test_create_actorklantcontact(self):
        list_url = reverse("klantinteracties:actorklantcontact-list")
        actor = ActorFactory.create()
        klantcontact = KlantcontactFactory.create()
        data = {
            "actor": {"uuid": str(actor.uuid)},
            "klantcontact": {"uuid": str(klantcontact.uuid)},
        }

        response = self.client.post(list_url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.json()

        self.assertEqual(data["actor"]["uuid"], str(actor.uuid))
        self.assertEqual(data["klantcontact"]["uuid"], str(klantcontact.uuid))

        with self.subTest("test_unique_together"):
            response = self.client.post(list_url, data)
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            data = response.json()
            self.assertEqual(
                data["invalidParams"],
                [
                    {
                        "name": "nonFieldErrors",
                        "code": "unique",
                        "reason": "De velden actor, klantcontact moeten een unieke set zijn.",
                    }
                ],
            )

    def test_update_actorklantcontact(self):
        actor, actor2 = ActorFactory.create_batch(2)
        klantcontact, klantcontact2 = KlantcontactFactory.create_batch(2)
        actorklantcontact = ActorKlantcontactFactory.create(
            actor=actor,
            klantcontact=klantcontact,
        )
        detail_url = reverse(
            "klantinteracties:actorklantcontact-detail",
            kwargs={"uuid": str(actorklantcontact.uuid)},
        )
        response = self.client.get(detail_url)
        data = response.json()

        self.assertEqual(data["actor"]["uuid"], str(actor.uuid))
        self.assertEqual(data["klantcontact"]["uuid"], str(klantcontact.uuid))

        data = {
            "actor": {"uuid": str(actor2.uuid)},
            "klantcontact": {"uuid": str(klantcontact2.uuid)},
        }

        response = self.client.put(detail_url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()

        self.assertEqual(data["actor"]["uuid"], str(actor2.uuid))
        self.assertEqual(data["klantcontact"]["uuid"], str(klantcontact2.uuid))

    def test_update_partial_actorklantcontact(self):
        actor, actor2 = ActorFactory.create_batch(2)
        klantcontact = KlantcontactFactory.create()
        actorklantcontact = ActorKlantcontactFactory.create(
            actor=actor,
            klantcontact=klantcontact,
        )
        detail_url = reverse(
            "klantinteracties:actorklantcontact-detail",
            kwargs={"uuid": str(actorklantcontact.uuid)},
        )
        response = self.client.get(detail_url)
        data = response.json()

        self.assertEqual(data["actor"]["uuid"], str(actor.uuid))
        self.assertEqual(data["klantcontact"]["uuid"], str(klantcontact.uuid))

        data = {
            "actor": {"uuid": str(actor2.uuid)},
        }

        response = self.client.patch(detail_url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()

        self.assertEqual(data["actor"]["uuid"], str(actor2.uuid))
        self.assertEqual(data["klantcontact"]["uuid"], str(klantcontact.uuid))

        with self.subTest("test_unique_together"):
            actorklantcontact = ActorKlantcontactFactory.create(
                actor=actor,
                klantcontact=klantcontact,
            )
            detail_url = reverse(
                "klantinteracties:actorklantcontact-detail",
                kwargs={"uuid": str(actorklantcontact.uuid)},
            )
            data = {
                "actor": {"uuid": str(actor2.uuid)},
            }

            # update new actorklantcontact object to have same data as the existing one.
            response = self.client.patch(detail_url, data)
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            data = response.json()
            self.assertEqual(
                data["invalidParams"],
                [
                    {
                        "name": "nonFieldErrors",
                        "code": "unique",
                        "reason": "De velden actor, klantcontact moeten een unieke set zijn.",
                    }
                ],
            )

    def test_destroy_actorklantcontact(self):
        actorklantcontact = ActorKlantcontactFactory.create()
        detail_url = reverse(
            "klantinteracties:actorklantcontact-detail",
            kwargs={"uuid": str(actorklantcontact.uuid)},
        )
        response = self.client.delete(detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        list_url = reverse("klantinteracties:actorklantcontact-list")
        response = self.client.get(list_url)
        data = response.json()
        self.assertEqual(data["count"], 0)


class MaakKlantcontactEndpointTests(APITestCase):
    maxDiff = None
    url = reverse("klantinteracties:maak-klantcontact-list")

    def test_create_success(self):
        post_data = {
            "klantcontact": KlantContactDataFactory.create(),
            "betrokkene": BetrokkeneDataFactory.create(),
            "onderwerpobject": OnderwerpObjectDataFactory.create(),
            "bijlagen": [BijlageDataFactory.create()],
        }

        response = self.client.post(self.url, post_data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)

        klantcontact = Klantcontact.objects.get()
        betrokkene = Betrokkene.objects.get()
        onderwerpobject = Onderwerpobject.objects.get()
        bijlage = Bijlage.objects.get()

        klantcontact_url = reverse(
            "klantinteracties:klantcontact-detail",
            kwargs={"uuid": str(klantcontact.uuid)},
        )
        betrokkene_url = reverse(
            "klantinteracties:betrokkene-detail",
            kwargs={"uuid": str(betrokkene.uuid)},
        )
        onderwerpobject_url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": str(onderwerpobject.uuid)},
        )
        bijlage_url = reverse(
            "klantinteracties:bijlage-detail",
            kwargs={"uuid": str(bijlage.uuid)},
        )

        klantcontact_url = f"http://testserver{klantcontact_url}"
        betrokkene_url = f"http://testserver{betrokkene_url}"
        onderwerpobject_url = f"http://testserver{onderwerpobject_url}"
        bijlage_url = f"http://testserver{bijlage_url}"

        data = response.json()

        self.assertEqual(
            list(data.keys()),
            ["klantcontact", "betrokkene", "onderwerpobject", "bijlagen"],
        )

        with self.subTest("Klantcontact response data is correct"):
            expected_klantcontact = {
                "uuid": str(klantcontact.uuid),
                "url": klantcontact_url,
                "gingOverOnderwerpobjecten": [
                    {
                        "url": onderwerpobject_url,
                        "uuid": str(onderwerpobject.uuid),
                    }
                ],
                "hadBetrokkenActoren": [],
                "hadBetrokkenen": [
                    {
                        "url": betrokkene_url,
                        "uuid": str(betrokkene.uuid),
                    }
                ],
                "indicatieContactGelukt": False,
                "hoofdOnderwerpType": "",
                "verdereActieOndernomen": False,
                "inhoud": "changed",
                "reactie": "",
                "kanaal": "changed",
                "leiddeTotInterneTaken": [],
                "metadata": {},
                "nummer": "007948723947",
                "referentienummer": None,
                "omvatteBijlagen": [
                    {
                        "url": bijlage_url,
                        "uuid": str(bijlage.uuid),
                    }
                ],
                "onderwerp": "changed",
                "plaatsgevondenOp": "2020-08-24T14:15:22Z",
                "taal": "de",
                "vertrouwelijk": False,
            }
            self.assertEqual(data["klantcontact"], expected_klantcontact)

        with self.subTest("Betrokkene response data is correct"):
            expected_betrokkene = {
                "uuid": str(betrokkene.uuid),
                "url": betrokkene_url,
                "hadKlantcontact": {
                    "url": klantcontact_url,
                    "uuid": str(klantcontact.uuid),
                },
                "wasPartij": None,
                "digitaleAdressen": [],
                "bezoekadres": {
                    "nummeraanduidingId": "1234567890000001",
                    "straatnaam": "straat",
                    "huisnummer": 10,
                    "huisnummertoevoeging": "A2",
                    "postcode": "1008 DG",
                    "stad": "Amsterdam",
                    "adresregel1": "adres1",
                    "adresregel2": "adres2",
                    "adresregel3": "adres3",
                    "land": "NL",
                },
                "correspondentieadres": {
                    "nummeraanduidingId": "1234567890000002",
                    "straatnaam": "straat",
                    "huisnummer": 10,
                    "huisnummertoevoeging": "A2",
                    "postcode": "1008 DG",
                    "stad": "Amsterdam",
                    "adresregel1": "adres1",
                    "adresregel2": "adres2",
                    "adresregel3": "adres3",
                    "land": "NL",
                },
                "contactnaam": {
                    "voorletters": "P",
                    "voornaam": "Phil",
                    "voorvoegselAchternaam": "",
                    "achternaam": "Bozeman",
                },
                "volledigeNaam": "Phil Bozeman",
                "rol": "vertegenwoordiger",
                "organisatienaam": "Whitechapel",
                "initiator": True,
            }
            self.assertEqual(data["betrokkene"], expected_betrokkene)
            self.assertEqual(betrokkene.klantcontact, klantcontact)

        with self.subTest("Onderwerpobject response data is correct"):
            expected_onderwerpobject = {
                "uuid": str(onderwerpobject.uuid),
                "url": onderwerpobject_url,
                "klantcontact": {
                    "url": klantcontact_url,
                    "uuid": str(klantcontact.uuid),
                },
                "wasKlantcontact": None,
                "onderwerpobjectidentificator": {
                    "codeObjecttype": "codeObjecttype",
                    "codeSoortObjectId": "codeSoortObjectId",
                    "objectId": "objectId",
                    "codeRegister": "codeRegister",
                },
            }
            self.assertEqual(data["onderwerpobject"], expected_onderwerpobject)
            self.assertEqual(onderwerpobject.klantcontact, klantcontact)

        with self.subTest("Bijlagen response data is correct"):
            expected_bijlagen = [
                {
                    "uuid": str(bijlage.uuid),
                    "url": bijlage_url,
                    "wasBijlageVanKlantcontact": {
                        "url": klantcontact_url,
                        "uuid": str(klantcontact.uuid),
                    },
                    "bijlageidentificator": {
                        "objectId": "objectId",
                        "codeObjecttype": "codeObjecttype",
                        "codeRegister": "codeRegister",
                        "codeSoortObjectId": "codeSoortObjectId",
                    },
                }
            ]
            self.assertEqual(data["bijlagen"], expected_bijlagen)
            self.assertEqual(bijlage.klantcontact, klantcontact)

    def test_create_klantcontact_validation_error(self):
        """
        If there are validation errors in the Klantcontact, no resources should be created
        """
        post_data = {
            "klantcontact": KlantContactDataFactory.create(taal="incorrect"),
            "betrokkene": BetrokkeneDataFactory.create(),
            "onderwerpobject": OnderwerpObjectDataFactory.create(),
        }

        response = self.client.post(self.url, post_data)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        data = response.json()
        self.assertEqual(
            data["invalidParams"],
            [
                {
                    "name": "klantcontact.taal",
                    "code": "max_length",
                    "reason": _(
                        "Zorg ervoor dat dit veld niet meer dan 3 karakters bevat."
                    ),
                }
            ],
        )

        self.assertFalse(Klantcontact.objects.exists())
        self.assertFalse(Betrokkene.objects.exists())
        self.assertFalse(Onderwerpobject.objects.exists())

    def test_create_betrokkene_validation_error(self):
        """
        If there are validation errors in the Betrokkene, no resources should be created
        """
        post_data = {
            "klantcontact": KlantContactDataFactory.create(),
            "betrokkene": BetrokkeneDataFactory.create(wasPartij="incorrect"),
            "onderwerpobject": OnderwerpObjectDataFactory.create(),
        }

        response = self.client.post(self.url, post_data)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        data = response.json()
        self.assertEqual(
            data["invalidParams"],
            [
                {
                    "name": "betrokkene.wasPartij.nonFieldErrors",
                    "code": "invalid",
                    "reason": _(
                        "Ongeldige data. Verwacht een dictionary, kreeg een str."
                    ),
                }
            ],
        )

        self.assertFalse(Klantcontact.objects.exists())
        self.assertFalse(Betrokkene.objects.exists())
        self.assertFalse(Onderwerpobject.objects.exists())

    def test_create_use_read_only_betrokkene_attributes(self):
        post_data = {
            "klantcontact": KlantContactDataFactory.create(),
            # `hadKlantcontact` field should be ignored
            "betrokkene": BetrokkeneDataFactory.create(hadKlantcontact="foobar"),
            "onderwerpobject": OnderwerpObjectDataFactory.create(),
        }

        response = self.client.post(self.url, post_data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)

        klantcontact = Klantcontact.objects.get()
        betrokkene = Betrokkene.objects.get()
        onderwerpobject = Onderwerpobject.objects.get()

        klantcontact_url = reverse(
            "klantinteracties:klantcontact-detail",
            kwargs={"uuid": str(klantcontact.uuid)},
        )
        betrokkene_url = reverse(
            "klantinteracties:betrokkene-detail",
            kwargs={"uuid": str(betrokkene.uuid)},
        )
        onderwerpobject_url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": str(onderwerpobject.uuid)},
        )

        klantcontact_url = f"http://testserver{klantcontact_url}"
        betrokkene_url = f"http://testserver{betrokkene_url}"
        onderwerpobject_url = f"http://testserver{onderwerpobject_url}"

        data = response.json()

        self.assertEqual(
            list(data.keys()),
            ["klantcontact", "betrokkene", "onderwerpobject", "bijlagen"],
        )

        with self.subTest("Klantcontact is linked to Betrokkene"):
            self.assertEqual(
                data["klantcontact"]["hadBetrokkenen"],
                [
                    {
                        "url": betrokkene_url,
                        "uuid": str(betrokkene.uuid),
                    }
                ],
            )

        with self.subTest("Betrokkene is linked to Klantcontact"):
            self.assertEqual(
                data["betrokkene"]["hadKlantcontact"],
                {
                    "url": klantcontact_url,
                    "uuid": str(klantcontact.uuid),
                },
            )
            self.assertEqual(betrokkene.klantcontact, klantcontact)

    def test_create_betrokkene_was_partij_and_partij(self):
        partij = PartijFactory.create(voorkeurs_digitaal_adres=None)
        post_data = {
            "klantcontact": KlantContactDataFactory.create(),
            # `partij` should be ignored
            "betrokkene": BetrokkeneDataFactory.create(
                partij="foobar", wasPartij={"uuid": str(partij.uuid)}
            ),
            "onderwerpobject": OnderwerpObjectDataFactory.create(),
        }

        response = self.client.post(self.url, post_data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)

        klantcontact = Klantcontact.objects.get()
        betrokkene = Betrokkene.objects.get()
        onderwerpobject = Onderwerpobject.objects.get()

        klantcontact_url = reverse(
            "klantinteracties:klantcontact-detail",
            kwargs={"uuid": str(klantcontact.uuid)},
        )
        betrokkene_url = reverse(
            "klantinteracties:betrokkene-detail",
            kwargs={"uuid": str(betrokkene.uuid)},
        )
        onderwerpobject_url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": str(onderwerpobject.uuid)},
        )

        klantcontact_url = f"http://testserver{klantcontact_url}"
        betrokkene_url = f"http://testserver{betrokkene_url}"
        onderwerpobject_url = f"http://testserver{onderwerpobject_url}"

        data = response.json()

        self.assertEqual(
            list(data.keys()),
            ["klantcontact", "betrokkene", "onderwerpobject", "bijlagen"],
        )

        with self.subTest("Klantcontact is linked to Betrokkene"):
            self.assertEqual(
                data["klantcontact"]["hadBetrokkenen"],
                [
                    {
                        "url": betrokkene_url,
                        "uuid": str(betrokkene.uuid),
                    }
                ],
            )

        with self.subTest("Betrokkene is linked to Klantcontact and Partij"):
            self.assertEqual(
                data["betrokkene"]["hadKlantcontact"],
                {
                    "url": klantcontact_url,
                    "uuid": str(klantcontact.uuid),
                },
            )
            self.assertEqual(betrokkene.klantcontact, klantcontact)
            self.assertEqual(betrokkene.partij, partij)

    def test_create_onderwerpobject_validation_error(self):
        """
        If there are validation errors in the Betrokkene, no resources should be created
        """
        post_data = {
            "klantcontact": KlantContactDataFactory.create(),
            "betrokkene": BetrokkeneDataFactory.create(),
            "onderwerpobject": OnderwerpObjectDataFactory.create(
                onderwerpobjectidentificator__objectId=True
            ),
        }

        response = self.client.post(self.url, post_data)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        data = response.json()
        self.assertEqual(
            data["invalidParams"],
            [
                {
                    "name": "onderwerpobject.onderwerpobjectidentificator.objectId",
                    "code": "invalid",
                    "reason": _("Not a valid string."),
                }
            ],
        )

        self.assertFalse(Klantcontact.objects.exists())
        self.assertFalse(Betrokkene.objects.exists())
        self.assertFalse(Onderwerpobject.objects.exists())

    def test_create_use_read_only_onderwerpobject_attributes(self):
        post_data = {
            "klantcontact": KlantContactDataFactory.create(),
            "betrokkene": BetrokkeneDataFactory.create(),
            # `klantcontact` field should be ignored
            "onderwerpobject": OnderwerpObjectDataFactory.create(klantcontact="foobar"),
        }

        response = self.client.post(self.url, post_data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)

        klantcontact = Klantcontact.objects.get()
        betrokkene = Betrokkene.objects.get()
        onderwerpobject = Onderwerpobject.objects.get()

        klantcontact_url = reverse(
            "klantinteracties:klantcontact-detail",
            kwargs={"uuid": str(klantcontact.uuid)},
        )
        betrokkene_url = reverse(
            "klantinteracties:betrokkene-detail",
            kwargs={"uuid": str(betrokkene.uuid)},
        )
        onderwerpobject_url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": str(onderwerpobject.uuid)},
        )

        klantcontact_url = f"http://testserver{klantcontact_url}"
        betrokkene_url = f"http://testserver{betrokkene_url}"
        onderwerpobject_url = f"http://testserver{onderwerpobject_url}"

        data = response.json()

        self.assertEqual(
            list(data.keys()),
            ["klantcontact", "betrokkene", "onderwerpobject", "bijlagen"],
        )

        with self.subTest("Klantcontact is linked to Betrokkene"):
            self.assertEqual(
                data["klantcontact"]["gingOverOnderwerpobjecten"],
                [
                    {
                        "url": onderwerpobject_url,
                        "uuid": str(onderwerpobject.uuid),
                    }
                ],
            )

        with self.subTest("Onderwerpobject is linked to Klantcontact"):
            self.assertEqual(
                data["onderwerpobject"]["klantcontact"],
                {
                    "url": klantcontact_url,
                    "uuid": str(klantcontact.uuid),
                },
            )
            self.assertEqual(onderwerpobject.klantcontact, klantcontact)

    def test_create_onderwerpobject_with_was_klantcontact(self):
        existing_klantcontact = KlantcontactFactory.create()
        existing_klantcontact_url = reverse(
            "klantinteracties:klantcontact-detail",
            kwargs={"uuid": str(existing_klantcontact.uuid)},
        )
        existing_klantcontact_url = f"http://testserver{existing_klantcontact_url}"
        post_data = {
            "klantcontact": KlantContactDataFactory.create(),
            "betrokkene": BetrokkeneDataFactory.create(),
            "onderwerpobject": OnderwerpObjectDataFactory.create(
                wasKlantcontact={"uuid": str(existing_klantcontact.uuid)}
            ),
        }

        response = self.client.post(self.url, post_data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)

        klantcontact = Klantcontact.objects.last()
        betrokkene = Betrokkene.objects.get()
        onderwerpobject = Onderwerpobject.objects.get()

        klantcontact_url = reverse(
            "klantinteracties:klantcontact-detail",
            kwargs={"uuid": str(klantcontact.uuid)},
        )
        betrokkene_url = reverse(
            "klantinteracties:betrokkene-detail",
            kwargs={"uuid": str(betrokkene.uuid)},
        )
        onderwerpobject_url = reverse(
            "klantinteracties:onderwerpobject-detail",
            kwargs={"uuid": str(onderwerpobject.uuid)},
        )

        klantcontact_url = f"http://testserver{klantcontact_url}"
        betrokkene_url = f"http://testserver{betrokkene_url}"
        onderwerpobject_url = f"http://testserver{onderwerpobject_url}"

        data = response.json()

        self.assertEqual(
            list(data.keys()),
            ["klantcontact", "betrokkene", "onderwerpobject", "bijlagen"],
        )

        with self.subTest("Klantcontact is linked to Betrokkene"):
            self.assertEqual(
                data["klantcontact"]["gingOverOnderwerpobjecten"],
                [
                    {
                        "url": onderwerpobject_url,
                        "uuid": str(onderwerpobject.uuid),
                    }
                ],
            )

        with self.subTest("Onderwerpobject is linked to Klantcontact"):
            self.assertEqual(
                data["onderwerpobject"]["klantcontact"],
                {
                    "url": klantcontact_url,
                    "uuid": str(klantcontact.uuid),
                },
            )
            self.assertEqual(
                data["onderwerpobject"]["wasKlantcontact"],
                {
                    "url": existing_klantcontact_url,
                    "uuid": str(existing_klantcontact.uuid),
                },
            )
            self.assertEqual(onderwerpobject.klantcontact, klantcontact)
            self.assertEqual(onderwerpobject.was_klantcontact, existing_klantcontact)

    def test_create_without_betrokkene_onderwerpobject_and_bijlagen(self):
        post_data = {
            "klantcontact": KlantContactDataFactory.create(),
        }

        response = self.client.post(self.url, post_data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)

        klantcontact = Klantcontact.objects.get()

        self.assertFalse(Betrokkene.objects.exists())
        self.assertFalse(Onderwerpobject.objects.exists())
        self.assertFalse(Bijlage.objects.exists())

        klantcontact_url = reverse(
            "klantinteracties:klantcontact-detail",
            kwargs={"uuid": str(klantcontact.uuid)},
        )

        klantcontact_url = f"http://testserver{klantcontact_url}"

        data = response.json()

        self.assertEqual(
            list(data.keys()),
            ["klantcontact", "betrokkene", "onderwerpobject", "bijlagen"],
        )

        with self.subTest("Klantcontact response data is correct"):
            expected_klantcontact = {
                "uuid": str(klantcontact.uuid),
                "url": klantcontact_url,
                "gingOverOnderwerpobjecten": [],
                "hadBetrokkenActoren": [],
                "hadBetrokkenen": [],
                "indicatieContactGelukt": False,
                "hoofdOnderwerpType": "",
                "verdereActieOndernomen": False,
                "inhoud": "changed",
                "reactie": "",
                "kanaal": "changed",
                "leiddeTotInterneTaken": [],
                "metadata": {},
                "nummer": "007948723947",
                "referentienummer": None,
                "omvatteBijlagen": [],
                "onderwerp": "changed",
                "plaatsgevondenOp": "2020-08-24T14:15:22Z",
                "taal": "de",
                "vertrouwelijk": False,
            }
            self.assertEqual(data["klantcontact"], expected_klantcontact)

        with self.subTest("Betrokkene is None in response"):
            self.assertEqual(data["betrokkene"], None)

        with self.subTest("Onderwerpobject is None in response"):
            self.assertEqual(data["onderwerpobject"], None)

        with self.subTest("Bijlagen is empty in response"):
            self.assertEqual(data["bijlagen"], [])

    def test_create_klantcontact_with_metadata(self):
        post_data = {
            "klantcontact": KlantContactDataFactory.create(),
            "betrokkene": BetrokkeneDataFactory.create(),
            "onderwerpobject": OnderwerpObjectDataFactory.create(),
        }

        with self.subTest("create_with_metadata"):
            post_data["klantcontact"]["metadata"] = {
                "Betreft": "Paspoortaanvraag",
                "Type": "Vraag",
            }

            response = self.client.post(self.url, post_data)

            self.assertEqual(
                response.status_code, status.HTTP_201_CREATED, response.data
            )
            self.assertEqual(
                response.json()["klantcontact"]["metadata"]["Betreft"],
                "Paspoortaanvraag",
            )

        with self.subTest("create_with_empty_metadata"):
            post_data["klantcontact"]["nummer"] = "794872312"
            post_data["klantcontact"]["metadata"] = {}

            response = self.client.post(self.url, post_data)

            self.assertEqual(response.status_code, status.HTTP_201_CREATED)
            self.assertEqual(response.json()["klantcontact"]["metadata"], {})

        with self.subTest("create_with_too_long_metadata_value"):
            post_data["klantcontact"]["nummer"] = "7948723946"
            post_data["klantcontact"]["metadata"] = {"Betreft": "x" * 256}

            response = self.client.post(self.url, post_data)

            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("metadata", response.json()["invalidParams"][0]["name"])

        with self.subTest("create_with_non_string_metadata_value_converts_to_string"):
            post_data["klantcontact"]["nummer"] = "7948723927"
            post_data["klantcontact"]["metadata"] = {"Betreft": 123}

            response = self.client.post(self.url, post_data)

            self.assertEqual(response.status_code, status.HTTP_201_CREATED)
            self.assertEqual(
                response.json()["klantcontact"]["metadata"]["Betreft"], "123"
            )

    def test_create_with_bijlagen(self):
        identificatoren = [
            {
                "objectId": object_id,
                "codeObjecttype": "DOCUMENT",
                "codeRegister": "open-zaak",
                "codeSoortObjectId": "uuid",
            }
            for object_id in ("1", "2")
        ]
        post_data = {
            "klantcontact": KlantContactDataFactory.create(),
            "bijlagen": [{"bijlageidentificator": i} for i in identificatoren],
        }

        response = self.client.post(self.url, post_data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)

        data = response.json()
        klantcontact = Klantcontact.objects.get()

        self.assertEqual(klantcontact.bijlage_set.count(), 2)
        self.assertEqual(
            [b["bijlageidentificator"] for b in data["bijlagen"]], identificatoren
        )
        self.assertEqual(len(data["klantcontact"]["omvatteBijlagen"]), 2)

    def test_create_with_empty_bijlagen(self):
        post_data = {
            "klantcontact": KlantContactDataFactory.create(),
            "bijlagen": [],
        }

        response = self.client.post(self.url, post_data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.json()["bijlagen"], [])

    def test_create_bijlage_validation_error(self):
        post_data = {
            "klantcontact": KlantContactDataFactory.create(),
            "bijlagen": [{"bijlageidentificator": {"objectId": "a" * 201}}],
        }

        response = self.client.post(self.url, post_data)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Klantcontact.objects.exists())

    def test_create_ignores_was_bijlage_van_klantcontact(self):
        other = KlantcontactFactory.create()
        post_data = {
            "klantcontact": KlantContactDataFactory.create(),
            "bijlagen": [
                {
                    "wasBijlageVanKlantcontact": {"uuid": str(other.uuid)},
                    "bijlageidentificator": {"objectId": "1"},
                }
            ],
        }

        response = self.client.post(self.url, post_data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(other.bijlage_set.count(), 0)
        self.assertEqual(
            response.json()["bijlagen"][0]["wasBijlageVanKlantcontact"]["uuid"],
            response.json()["klantcontact"]["uuid"],
        )
