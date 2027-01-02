package dev.skyforge.ai.heart;

import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;

/** Tells a pilot's game that they are flying a suit from afar, and where their own body sits. */
public record RemoteLink(boolean on, boolean same, double x, double y, double z) implements CustomPacketPayload {
   public static final Type<RemoteLink> TYPE = new Type<>(ResourceLocation.fromNamespaceAndPath("skyforge", "remote_link"));
   public static final StreamCodec<RegistryFriendlyByteBuf, RemoteLink> CODEC = StreamCodec.of((b, r) -> {
      b.writeBoolean(r.on);
      b.writeBoolean(r.same);
      b.writeDouble(r.x);
      b.writeDouble(r.y);
      b.writeDouble(r.z);
   }, b -> new RemoteLink(b.readBoolean(), b.readBoolean(), b.readDouble(), b.readDouble(), b.readDouble()));

   @Override
   public Type<RemoteLink> type() {
      return TYPE;
   }
}
