import asyncio
import unittest
from fractions import Fraction
from unique_interface.realtime import answer


class WebRTCTest(unittest.IsolatedAsyncioTestCase):
    async def test_negotiated_audio_roundtrip(self):
        from aiortc import (
            RTCPeerConnection,
            RTCConfiguration,
            RTCSessionDescription,
            AudioStreamTrack,
        )
        from unittest.mock import patch

        local_only = patch("aioice.ice.get_host_addresses", return_value=["127.0.0.1"])
        local_only.start()
        self.addCleanup(local_only.stop)
        config = RTCConfiguration(iceServers=[])
        client = RTCPeerConnection(config)
        servers = set()
        delivered = asyncio.Event()
        client.addTrack(AudioStreamTrack())
        processed = []

        def transform(kind, frame):
            processed.append((kind, frame.samples))
            return frame

        tasks = []

        @client.on("track")
        def on_track(track):
            async def receive():
                frame = await track.recv()
                if frame.samples:
                    delivered.set()

            tasks.append(asyncio.create_task(receive()))

        try:
            await client.setLocalDescription(await client.createOffer())
            response = await answer(
                {"sdp": client.localDescription.sdp, "type": "offer"},
                transform,
                servers,
                config,
                1,
            )
            await client.setRemoteDescription(RTCSessionDescription(**response))
            await asyncio.wait_for(delivered.wait(), 10)
            self.assertEqual(processed[0][0], "audio")
        finally:
            await client.close()
            await asyncio.gather(*(s.close() for s in list(servers)))
            await asyncio.gather(*tasks, return_exceptions=True)
