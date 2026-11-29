"""Negotiate WebRTC tracks and call a Python transform for each decoded frame."""

import asyncio
import inspect


async def answer(offer, transform, peers, config, limit):
    from aiortc import RTCPeerConnection, RTCSessionDescription, MediaStreamTrack

    if len(peers) >= limit:
        raise OverflowError()
    if offer["type"] != "offer":
        raise ValueError("Expected an SDP offer.")
    pc = RTCPeerConnection(configuration=config)
    peers.add(pc)

    async def close():
        peers.discard(pc)
        await pc.close()

    @pc.on("connectionstatechange")
    async def state():
        if pc.connectionState in {"failed", "closed", "disconnected"}:
            peers.discard(pc)
            if pc.connectionState != "closed":
                await pc.close()

    @pc.on("track")
    def track(source):
        class Transform(MediaStreamTrack):
            kind = source.kind

            async def recv(self):
                frame = await source.recv()
                if inspect.iscoroutinefunction(transform):
                    result = await transform(source.kind, frame)
                else:
                    result = await asyncio.to_thread(transform, source.kind, frame)
                if result is None:
                    return frame
                result.pts, result.time_base = frame.pts, frame.time_base
                return result

        pc.addTrack(Transform())

    try:
        await pc.setRemoteDescription(RTCSessionDescription(**offer))
        await pc.setLocalDescription(await pc.createAnswer())

        async def expire():
            await asyncio.sleep(45)
            if pc in peers and pc.connectionState != "connected":
                await close()

        asyncio.create_task(expire())
        return {"sdp": pc.localDescription.sdp, "type": pc.localDescription.type}
    except BaseException:
        await close()
        raise
