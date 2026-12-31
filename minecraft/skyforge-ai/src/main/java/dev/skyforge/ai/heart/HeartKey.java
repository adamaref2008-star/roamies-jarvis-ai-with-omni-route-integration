package dev.skyforge.ai.heart;

import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;

/** A key press: call the suit, or take it off. */
public record HeartKey(boolean call) implements CustomPacketPayload {
   public static final Type<HeartKey> TYPE = new Type<>(ResourceLocation.fromNamespaceAndPath("skyforge", "heart"));
   public static final StreamCodec<RegistryFriendlyByteBuf, HeartKey> CODEC = StreamCodec.composite(ByteBufCodecs.BOOL, HeartKey::call, HeartKey::new);

   @Override
   public Type<HeartKey> type() {
      return TYPE;
   }
}
