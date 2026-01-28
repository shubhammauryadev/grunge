from uuid import UUID

from furl import furl
from rest_framework import status
from rest_framework.reverse import reverse as drf_reverse

from . import BaseAPITestCase
from ..models import Playlist, PlaylistTrack, Track


class PlaylistTests(BaseAPITestCase):
    def setUp(self):
        self.playlist_name = "Morning Mix"
        self.playlist_updated_name = "Evening Mix"
        self.track_uuid_1 = UUID("b3083319-47a9-40ed-a4e0-a79d050d9df7")
        self.track_uuid_2 = UUID("8f43d120-3a6f-45e7-9446-8b6b6ef5563c")
        self.playlist = Playlist.objects.create(name=self.playlist_name)
        self._set_playlist_tracks(
            self.playlist, [self.track_uuid_1, self.track_uuid_2]
        )

    def test_list_playlists(self):
        # Should be able to fetch the list of playlists.
        Playlist.objects.create(name="Afterhours")
        url = drf_reverse("playlist-list", kwargs={"version": self.version})
        r = self.client.get(url)
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r.data["count"], 2)

    def test_search_playlists(self):
        # Should be able to search for playlists by `name`.
        url = drf_reverse("playlist-list", kwargs={"version": self.version})
        url = furl(url).set({"name": "Morning"}).url
        r = self.client.get(url)
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r.data["count"], 1)
        self.assertEqual(r.data["results"][0]["name"], self.playlist_name)

    def test_get_playlist(self):
        # Should be able to fetch a playlist by its `uuid`.
        url = drf_reverse(
            "playlist-detail",
            kwargs={"version": self.version, "uuid": self.playlist.uuid},
        )
        r = self.client.get(url)
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r.data["name"], self.playlist_name)
        self.assertEqual(r.data["tracks"], [self.track_uuid_1, self.track_uuid_2])

    def test_create_playlist(self):
        # Should be able to create a playlist with 0 or more tracks.
        url = drf_reverse("playlist-list", kwargs={"version": self.version})
        payload = {
            "name": "Chill Cuts",
            "tracks": [self.track_uuid_2, self.track_uuid_1],
        }
        r = self.client.post(url, payload, format="json")
        self.assertEqual(r.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r.data["name"], payload["name"])
        self.assertEqual(r.data["tracks"], payload["tracks"])

    def test_update_playlist(self):
        # Should be able to change a playlist's `name`, and add, remove,
        # or re-order tracks.
        url = drf_reverse(
            "playlist-detail",
            kwargs={"version": self.version, "uuid": self.playlist.uuid},
        )
        payload = {
            "name": self.playlist_updated_name,
            "tracks": [self.track_uuid_2],
        }
        r = self.client.patch(url, payload, format="json")
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r.data["name"], self.playlist_updated_name)
        self.assertEqual(r.data["tracks"], [self.track_uuid_2])

    def test_delete_playlist(self):
        # Should be able to delete a playlist by `uuid`.
        url = drf_reverse(
            "playlist-detail",
            kwargs={"version": self.version, "uuid": self.playlist.uuid},
        )
        r = self.client.delete(url)
        self.assertEqual(r.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Playlist.objects.filter(uuid=self.playlist.uuid).exists())

    def _set_playlist_tracks(self, playlist, track_uuids):
        track_map = {
            str(track.uuid): track
            for track in Track.objects.filter(uuid__in=track_uuids)
        }
        playlist.playlist_tracks.all().delete()
        PlaylistTrack.objects.bulk_create(
            [
                PlaylistTrack(
                    playlist=playlist,
                    track=track_map[str(track_uuid)],
                    position=index,
                )
                for index, track_uuid in enumerate(track_uuids, start=1)
            ]
        )
