from django.db import transaction
from furl import furl
from rest_framework import serializers
from rest_framework.reverse import reverse as drf_reverse

from .fields import UUIDHyperlinkedIdentityField
from .models import Album, Artist, Playlist, PlaylistTrack, Track


class TrackAlbumArtistSerializer(serializers.ModelSerializer):
    uuid = serializers.ReadOnlyField()
    url = UUIDHyperlinkedIdentityField(view_name="artist-detail")

    class Meta:
        model = Artist
        fields = ("uuid", "url", "name")


class TrackAlbumSerializer(serializers.ModelSerializer):
    uuid = serializers.ReadOnlyField()
    url = UUIDHyperlinkedIdentityField(view_name="album-detail")
    artist = TrackAlbumArtistSerializer()

    class Meta:
        model = Album
        fields = ("uuid", "url", "name", "artist")


class TrackSerializer(serializers.ModelSerializer):
    uuid = serializers.ReadOnlyField()
    url = UUIDHyperlinkedIdentityField(view_name="track-detail")
    album = TrackAlbumSerializer()

    class Meta:
        model = Track
        fields = ("uuid", "url", "name", "number", "album")


class AlbumTrackSerializer(TrackSerializer):
    uuid = serializers.ReadOnlyField()
    url = UUIDHyperlinkedIdentityField(view_name="track-detail")

    class Meta:
        model = Track
        fields = ("uuid", "url", "name", "number")


class AlbumArtistSerializer(serializers.ModelSerializer):
    uuid = serializers.ReadOnlyField()
    url = UUIDHyperlinkedIdentityField(view_name="artist-detail")

    class Meta:
        model = Artist
        fields = ("uuid", "url", "name")


class AlbumSerializer(serializers.ModelSerializer):
    uuid = serializers.ReadOnlyField()
    url = UUIDHyperlinkedIdentityField(view_name="album-detail")
    artist = AlbumArtistSerializer()
    tracks = AlbumTrackSerializer(many=True)

    class Meta:
        model = Album
        fields = ("uuid", "url", "name", "year", "artist", "tracks")


class ArtistSerializer(serializers.ModelSerializer):
    uuid = serializers.ReadOnlyField()
    url = UUIDHyperlinkedIdentityField(view_name="artist-detail")
    albums_url = serializers.SerializerMethodField()

    class Meta:
        model = Artist
        fields = ("uuid", "url", "name", "albums_url")

    def get_albums_url(self, artist):
        path = drf_reverse("album-list", request=self.context["request"])
        return furl(path).set({"artist_uuid": artist.uuid}).url


class PlaylistSerializer(serializers.ModelSerializer):
    uuid = serializers.ReadOnlyField()
    url = UUIDHyperlinkedIdentityField(view_name="playlist-detail")
    tracks = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        write_only=True,
        allow_empty=True,
    )

    class Meta:
        model = Playlist
        fields = ("uuid", "url", "name", "tracks")

    def to_representation(self, instance):
        data = super().to_representation(instance)
        ordered_track_uuids = list(
            instance.playlist_tracks.order_by("position").values_list(
                "track__uuid", flat=True
            )
        )
        data["tracks"] = ordered_track_uuids
        return data

    def validate_tracks(self, tracks):
        if len(tracks) != len(set(tracks)):
            raise serializers.ValidationError("Tracks must be unique per playlist.")
        return tracks

    def create(self, validated_data):
        tracks = validated_data.pop("tracks", None)
        with transaction.atomic():
            playlist = super().create(validated_data)
            self._set_tracks(playlist, tracks)
        return playlist

    def update(self, instance, validated_data):
        tracks = validated_data.pop("tracks", None)
        with transaction.atomic():
            playlist = super().update(instance, validated_data)
            if tracks is not None:
                self._set_tracks(playlist, tracks)
        return playlist

    def _set_tracks(self, playlist, tracks):
        if tracks is None:
            return
        track_map = {
            str(track.uuid): track
            for track in Track.objects.filter(uuid__in=tracks)
        }
        missing = [
            str(track_uuid)
            for track_uuid in tracks
            if str(track_uuid) not in track_map
        ]
        if missing:
            raise serializers.ValidationError(
                {"tracks": f"Unknown track UUIDs: {', '.join(missing)}"}
            )
        playlist.playlist_tracks.all().delete()
        playlist_tracks = [
            PlaylistTrack(
                playlist=playlist,
                track=track_map[str(track_uuid)],
                position=index,
            )
            for index, track_uuid in enumerate(tracks, start=1)
        ]
        PlaylistTrack.objects.bulk_create(playlist_tracks)
