package dev.skyforge.ai.forge;

import com.google.gson.JsonObject;
import com.mojang.serialization.MapCodec;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.protocol.Packet;
import net.minecraft.network.protocol.game.ClientGamePacketListener;
import net.minecraft.network.protocol.game.ClientboundBlockEntityDataPacket;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.BaseEntityBlock;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.BlockEntityTicker;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.VoxelShape;
import net.neoforged.neoforge.network.PacketDistributor;

/** The machine that prints a designed suit from the feet up, in front of whoever asked for it. */
public class PrinterBlock extends BaseEntityBlock {
   private static final MapCodec<PrinterBlock> CODEC = simpleCodec(PrinterBlock::new);
   private static final VoxelShape PAD = box(0, 0, 0, 16, 3, 16), FULL = box(0, 0, 0, 16, 16, 16);
   public static final int TIME = 260, SEATED = 34;
   /** Opens the forge screen; set by the game's own side. */
   public static Runnable open = () -> { };

   public PrinterBlock(Properties props) {
      super(props);
   }

   @Override
   protected MapCodec<PrinterBlock> codec() {
      return CODEC;
   }

   @Override
   protected RenderShape getRenderShape(BlockState state) {
      return RenderShape.MODEL;
   }

   /** It turns its open side to whoever puts it down. */
   @Override
   public void setPlacedBy(net.minecraft.world.level.Level l, BlockPos at, BlockState s, net.minecraft.world.entity.LivingEntity who, net.minecraft.world.item.ItemStack stack) {
      if (who != null && l.getBlockEntity(at) instanceof Machine m) {
         m.yaw = who.getDirection().getOpposite().toYRot();
         m.setChanged();
      }
   }

   @Override
   protected VoxelShape getShape(BlockState s, BlockGetter l, BlockPos p, CollisionContext c) {
      return FULL;                                 // easy to click, though only the pad is solid
   }

   @Override
   protected VoxelShape getCollisionShape(BlockState s, BlockGetter l, BlockPos p, CollisionContext c) {
      return PAD;
   }

   /** Stepping into the machine puts a finished suit on. */
   @Override
   protected void entityInside(BlockState state, Level level, BlockPos pos, Entity who) {
      if (who instanceof ServerPlayer p && p.blockPosition().equals(pos) && level.getBlockEntity(pos) instanceof Machine m && m.suit() != null && m.age >= TIME + 20) {
         if (!m.cored) {
            if (level.getGameTime() - m.inside > 5) {        // just stepped in, not still standing there
               Seat.offer(p, m);
            }
            m.inside = level.getGameTime();
         } else if (m.seat >= SEATED && Forge.wear(p, m.suit(), true, m.tier, m.core)) {
            m.clear();
         }
      }
   }

   @Override
   public BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
      return new Machine(pos, state);
   }

   @Override
   public <T extends BlockEntity> BlockEntityTicker<T> getTicker(Level level, BlockState state, BlockEntityType<T> type) {
      return createTickerHelper(type, Forge.PRINTER_ENTITY.get(), (l, pos, s, m) -> m.tick());
   }

   @Override
   protected InteractionResult useWithoutItem(BlockState state, Level level, BlockPos pos, Player player, BlockHitResult hit) {
      if (level.getBlockEntity(pos) instanceof Machine m) {
         if (m.suit() == null) {
            if (level.isClientSide) {
               open.run();
            }
         } else if (player instanceof ServerPlayer p) {
            if (m.age < TIME) {
               PowerSystem.message(p, m.suit().displayName + " is " + m.age * 100 / TIME + "% printed");
            } else if (!m.cored) {
               Seat.offer(p, m);
            } else if (m.seat < SEATED) {
               PowerSystem.message(p, "The core is going in");
            } else if (Forge.wear(p, m.suit(), false, m.tier, m.core)) {
               m.clear();
            } else {
               PowerSystem.message(p, "Another suit is already on its way to you");
            }
         }
      }
      return InteractionResult.sidedSuccess(level.isClientSide);
   }

   @Override
   protected void onRemove(BlockState state, Level level, BlockPos pos, BlockState now, boolean moved) {
      if (!state.is(now.getBlock()) && level.getBlockEntity(pos) instanceof Machine m && !level.isClientSide && m.suit() != null && (m.paid || m.age >= TIME)) {
         Forge.cored(Forge.pieces(m.suit()), m.tier, m.core).values().forEach(s -> popResource(level, pos, s));
      }
      super.onRemove(state, level, pos, now, moved);
   }

   public static class Machine extends BlockEntity {
      public int slot = -1, age;
      public float yaw;
      boolean paid;
      /** The core picked for it: its tier, which designed one it is, and how far it is on its way in. */
      public boolean cored;
      public int tier, seat;
      public String core = "";
      long inside;
      private UUID owner;

      public Machine(BlockPos pos, BlockState state) {
         super(Forge.PRINTER_ENTITY.get(), pos, state);
      }

      /** What is in the machine, if its design still exists. */
      public Suit suit() {
         return slot >= 0 && slot < Slots.COUNT && Forge.of(Forge.suit(slot)) != null ? Forge.suit(slot) : null;
      }

      void begin(ServerPlayer p, int what, boolean cost) {
         slot = what;
         age = 0;
         empty();
         paid = cost;
         owner = p.getUUID();
         yaw = (float)Math.toDegrees(Math.atan2(p.getZ() - worldPosition.getZ() - 0.5, p.getX() - worldPosition.getX() - 0.5)) - 90;
         tell();
         level.playSound(null, worldPosition, SoundEvents.BEACON_ACTIVATE, SoundSource.BLOCKS, 1, 1.3F);
      }

      void clear() {
         slot = -1;
         age = 0;
         empty();
         paid = false;
         tell();
      }

      private void empty() {
         cored = false;
         tier = seat = 0;
         core = "";
      }

      void seat(int strong, String id) {
         cored = true;
         tier = strong;
         core = id;
         seat = 0;
         tell();
         level.playSound(null, worldPosition, ModContent.CORE_INSERT.get(), SoundSource.BLOCKS, 1, 0.9F);
      }

      private void tell() {
         setChanged();
         level.sendBlockUpdated(worldPosition, getBlockState(), getBlockState(), Block.UPDATE_CLIENTS);
      }

      private void tick() {
         if (slot >= 0 && cored && seat < SEATED) {
            seat++;
            if (seat == 26 && !level.isClientSide) {
               level.playSound(null, worldPosition, ModContent.CORE_ON.get(), SoundSource.BLOCKS, 1, 1.2F);
            }
         }
         if (slot < 0 || age >= TIME + 20) {
            return;
         }
         age++;
         if (level.isClientSide) {
            return;
         }
         if (suit() == null) {
            clear();
            return;
         }
         if (age % 20 == 0) {
            setChanged();
         }
         if (age % 24 == 1) {
            level.playSound(null, worldPosition, ModContent.SERVO.get(), SoundSource.BLOCKS, 0.7F, 0.8F + age * 0.6F / TIME);
         }
         if (age % 30 == 12) {
            level.playSound(null, worldPosition, ModContent.BEAM.get(), SoundSource.BLOCKS, 0.35F, 1.5F);
         }
         if (age == TIME) {
            tell();
            level.playSound(null, worldPosition, ModContent.CORE_ON.get(), SoundSource.BLOCKS, 1, 1);
            if (owner != null && level.getPlayerByUUID(owner) instanceof ServerPlayer p) {
               PowerSystem.message(p, suit().displayName + " is printed - pick its core");
               JsonObject o = new JsonObject();
               o.addProperty("t", "printed");
               o.addProperty("name", suit().displayName);
               PacketDistributor.sendToPlayer(p, Note.of(o));
               if (p.distanceToSqr(worldPosition.getCenter()) < 100) {
                  Seat.offer(p, this);
                  inside = level.getGameTime() + 20;
               }
            }
         }
      }

      @Override
      protected void saveAdditional(CompoundTag tag, HolderLookup.Provider r) {
         super.saveAdditional(tag, r);
         tag.putInt("slot", slot);
         tag.putInt("age", age);
         tag.putFloat("yaw", yaw);
         tag.putBoolean("paid", paid);
         tag.putBoolean("cored", cored);
         tag.putInt("tier", tier);
         tag.putInt("seat", seat);
         tag.putString("core", core);
         if (owner != null) {
            tag.putUUID("owner", owner);
         }
      }

      @Override
      protected void loadAdditional(CompoundTag tag, HolderLookup.Provider r) {
         super.loadAdditional(tag, r);
         slot = tag.contains("slot") ? tag.getInt("slot") : -1;
         age = tag.getInt("age");
         yaw = tag.getFloat("yaw");
         paid = tag.getBoolean("paid");
         cored = tag.getBoolean("cored");
         tier = tag.getInt("tier");
         seat = tag.getInt("seat");
         core = tag.getString("core");
         owner = tag.hasUUID("owner") ? tag.getUUID("owner") : null;
      }

      @Override
      public CompoundTag getUpdateTag(HolderLookup.Provider r) {
         return saveCustomOnly(r);
      }

      @Override
      public Packet<ClientGamePacketListener> getUpdatePacket() {
         return ClientboundBlockEntityDataPacket.create(this);
      }
   }
}
