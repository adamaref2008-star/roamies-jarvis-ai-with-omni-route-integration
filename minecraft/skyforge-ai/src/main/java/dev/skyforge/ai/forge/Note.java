package dev.skyforge.ai.forge;

import com.google.gson.JsonObject;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;

/** Everything the forge sends, either way: one small JSON message. */
public record Note(String json) implements CustomPacketPayload {
   private static final int MOST = 500000;
   public static final Type<Note> TYPE = new Type<>(ResourceLocation.fromNamespaceAndPath("skyforge", "forge"));
   public static final StreamCodec<RegistryFriendlyByteBuf, Note> CODEC =
      StreamCodec.of((b, n) -> b.writeUtf(n.json, MOST), b -> new Note(b.readUtf(MOST)));

   static Note of(JsonObject o) {
      return new Note(o.toString());
   }

   @Override
   public Type<Note> type() {
      return TYPE;
   }
}
