package dev.skyforge.ai.heart;

import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;

/** A key press: take the suit off (0), call it (1), or fly it from afar (2). */
public record HeartKey(int what) implements CustomPacketPayload {
   public static final Type<HeartKey> TYPE = new Type<>(ResourceLocation.fromNamespaceAndPath("skyforge", "heart"));
   public static final StreamCodec<RegistryFriendlyByteBuf, HeartKey> CODEC = StreamCodec.composite(ByteBufCodecs.VAR_INT, HeartKey::what, HeartKey::new);

   @Override
   public Type<HeartKey> type() {
      return TYPE;
   }
}
